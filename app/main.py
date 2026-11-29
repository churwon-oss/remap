from __future__ import annotations

import asyncio
import contextvars
from contextlib import asynccontextmanager, suppress
import json
import math
import os
from io import BytesIO
from pathlib import Path
import random
import re
import socket
import string
import subprocess
import sys
import time
import uuid
import urllib.error
import urllib.request
from urllib.parse import quote
from dataclasses import dataclass, field
from typing import Any

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from fastapi.responses import HTMLResponse, JSONResponse, Response, StreamingResponse

from .runtime_config import (
    APP_VERSION,
    DEFAULT_GEMINI_MODEL,
    build_windows_internet_shortcut,
    create_windows_shell_link,
    get_ip_candidates,
    local_settings_allowed,
    runtime_settings,
)
from .gemini_transport import (
    GeminiCertificateError,
    open_verified_url,
)
from .ui_theme import ICON_SPRITE, WORLD_BACKDROP, icon, shared_css
from .ui_screens import (
    CEREMONY_CSS,
    STUDENT_CSS,
    TEACHER_CSS,
    WORLD_CANVAS_JS,
)

@asynccontextmanager
async def lifespan(_: FastAPI):
    timer_task = asyncio.create_task(game_timer_loop())
    try:
        yield
    finally:
        timer_task.cancel()
        with suppress(asyncio.CancelledError):
            await timer_task

app = FastAPI(title='ReMap Core', version=APP_VERSION, lifespan=lifespan)

STATIC_DIR = Path(__file__).resolve().parent / 'static'
STATIC_DIR.mkdir(exist_ok=True)
app.mount('/static', StaticFiles(directory=str(STATIC_DIR)), name='static')

def get_lan_ip() -> str:
    """Return a likely LAN IPv4 address for phones/tablets on the same network."""
    configured = runtime_settings.public_host()
    if configured and configured not in {'127.0.0.1', '::1', 'localhost'}:
        return configured
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            # No packet is actually sent; connect() lets the OS choose the outbound interface.
            sock.connect(('8.8.8.8', 80))
            ip = sock.getsockname()[0]
            if ip and not ip.startswith('127.'):
                return ip
    except OSError:
        pass
    try:
        ip = socket.gethostbyname(socket.gethostname())
        if ip and not ip.startswith('127.'):
            return ip
    except OSError:
        pass
    return '127.0.0.1'

REMAP_RENDER_ORIGIN = 'https://remap-oxrv.onrender.com'

def get_network_base_url(request: Request) -> str:
    """Return the fixed public origin for the dedicated Render build.

    This upload package is intentionally separate from the local Windows build.
    QR codes, copied student links, and teacher links must never expose Render's
    internal 10.x/172.x service address. An explicitly configured public origin
    may override the default, but the fallback is always the published Render URL.
    """
    configured_origin = os.environ.get('REMAP_PUBLIC_BASE_URL', '').strip().rstrip('/')
    if configured_origin.startswith('https://') and '.onrender.com' in configured_origin:
        return configured_origin
    return REMAP_RENDER_ORIGIN

def normalize_room_code(value: str | None) -> str:
    allowed = string.ascii_uppercase + string.digits
    return ''.join(ch for ch in str(value or '').upper() if ch in allowed)[:4]

DEFAULTS = {
    'room_title': 'REMAP 방제목',
    'teacher_owner': '',
    'room_code': '',
    'game_mode': 'solo',
    'team_count': 4,
    'map_type': 'open',
    'treasure_enabled': False,
    'map_width': 1060,
    'map_height': 612,
    'question_count': 1,
    'question_time_limit': 20,
    'total_game_time': 180,
    'score_win': 3,
    'score_draw': 1,
    'score_lose': 0,
    'player_speed': 7.5,
    'background_data_url': None,
}

MAX_NICKNAME_LEN = 12
MAX_ROOM_TITLE_LEN = 50
MAX_QUESTION_TEXT_LEN = 240
MAX_CHOICE_TEXT_LEN = 100
MAX_BACKGROUND_DATA_URL_LEN = 2_000_000
CLIENT_MOVE_SEND_INTERVAL = 1 / 20
PLAYER_POSITION_BROADCAST_INTERVAL = 1 / 15
TEACHER_POSITION_BROADCAST_INTERVAL = 1 / 8
# 학생 브라우저는 20초마다 존재 신호를 보냅니다. 서버는 30초 간격으로
# 접속 상태를 점검하고 65초 동안 응답이 없으면 현재 참가자/미제출자 수에서
# 제외합니다. 정상적인 WebSocket 종료는 즉시 비접속으로 반영됩니다.
PLAYER_HEARTBEAT_INTERVAL_SECONDS = 20
PRESENCE_SWEEP_INTERVAL_SECONDS = 30
PRESENCE_TIMEOUT_SECONDS = 65
DISCONNECT_GRACE_SECONDS = 65
PENDING_PRESENCE_TIMEOUT_SECONDS = 65

def clean_text(value: Any, limit: int) -> str:
    text = str(value or '')
    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)
    # Public-service hardening: keep user text printable, but do not preserve
    # raw HTML tag brackets in room titles, nicknames, questions, or choices.
    text = text.replace('<', '').replace('>', '')
    return text.strip()[:limit]

def clamp_int(value: Any, default: int, minimum: int, maximum: int) -> int:
    try:
        number = int(float(value))
    except (TypeError, ValueError, OverflowError):
        return default
    return max(minimum, min(maximum, number))

def clamp_float(value: Any, default: float, minimum: float, maximum: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(number):
        return default
    return max(minimum, min(maximum, number))

BLOCKED_PROFANITY_TERMS = [
    '시발', '씨발', 'ㅅㅂ', 'ㅆㅂ', '병신', '븅신', '개새끼', '새끼', '지랄',
    '꺼져', '좆', '존나', '졸라', '개같', '미친놈', '미친년', 'fuck', 'shit'
]

def _normalize_for_profanity(value: Any) -> str:
    text = str(value or '').lower()
    return re.sub(r'[^0-9a-zㄱ-ㅎ가-힣]+', '', text)

def find_blocked_profanity(value: Any) -> str | None:
    normalized = _normalize_for_profanity(value)
    for term in BLOCKED_PROFANITY_TERMS:
        if term in normalized:
            return term
    return None

TEAM_ORDER = ['A', 'B', 'C', 'D', 'E']
TEAM_COLORS = {
    'A': '#3f8fe0',  # 파랑 - 하늘색 배경보다 한 단계 진해 맵에서 분리된다
    'B': '#e8513f',  # 빨강 - 토마토 악센트 계열
    'C': '#ffd341',  # 노랑 - 햇살 Primary 계열
    'D': '#2f9e4f',  # 초록 - 잔디(#7cc44a)보다 어두워 바닥과 섞이지 않는다
    'E': '#9aa6b4',  # 회색 - 살짝 따뜻한 회색
}
CHAR_COLORS = [
    # 파랑 계열                      청록 계열
    '#3f8fe0', '#57c6ec', '#2b5fb8', '#27407e', '#1aa892', '#7fdcb4',
    # 초록·라임                      노랑·주황 계열
    '#2f9e4f', '#d6e85f', '#ffd341', '#efa21f', '#f4802f', '#f9b982',
    # 빨강 계열                       분홍·보라 계열
    '#f79a93', '#e8513f', '#ad2e22', '#ec6f9e', '#bda9e8', '#8a6ad0',
    '#6a4aa8', '#cc5fcf', '#a2683a', '#fff6e4', '#333f52',
]

def normalize_hex_color(value: str | None, default: str = '#3f8fe0') -> str:
    raw = str(value or '').strip().lstrip('#')
    if len(raw) == 3 and all(ch in '0123456789abcdefABCDEF' for ch in raw):
        raw = ''.join(ch * 2 for ch in raw)
    if len(raw) != 6 or any(ch not in '0123456789abcdefABCDEF' for ch in raw):
        return default
    return '#' + raw.lower()

def hex_to_rgb_tuple(value: str) -> tuple[int, int, int]:
    normalized = normalize_hex_color(value)
    return tuple(int(normalized[i:i+2], 16) for i in (1, 3, 5))

def blend_colors(value: str, target: str, amount: float) -> str:
    amount = max(0.0, min(1.0, amount))
    sr, sg, sb = hex_to_rgb_tuple(value)
    tr, tg, tb = hex_to_rgb_tuple(target)
    rr = round(sr + (tr - sr) * amount)
    rg = round(sg + (tg - sg) * amount)
    rb = round(sb + (tb - sb) * amount)
    return f'#{rr:02x}{rg:02x}{rb:02x}'

def lighten_hex(value: str, amount: float) -> str:
    return blend_colors(value, '#ffffff', amount)

def darken_hex(value: str, amount: float) -> str:
    return blend_colors(value, '#000000', amount)

def build_character_svg(color_value: str | None) -> str:
    """Return the uploaded mascot SVG recolored to the requested player color."""
    body = normalize_hex_color(color_value)
    dark = darken_hex(body, 0.34)
    darker = darken_hex(body, 0.58)
    light = lighten_hex(body, 0.34)
    asset = STATIC_DIR / 'remap_character.svg'
    try:
        svg = asset.read_text(encoding='utf-8')
    except Exception:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128"><rect width="128" height="128" rx="24" fill="{body}"/><circle cx="44" cy="50" r="9" fill="#fff"/><circle cx="84" cy="50" r="9" fill="#fff"/><rect x="24" y="80" width="80" height="12" rx="6" fill="{darker}"/></svg>'

    # Canvas drawImage can fail on SVG files that keep an external DOCTYPE.
    # Strip XML/DOCTYPE headers and keep the pure inline SVG content.
    svg = re.sub(r'<\?xml[^>]*>\s*', '', svg, flags=re.IGNORECASE)
    svg = re.sub(r'<!DOCTYPE[^>]*(?:\[[\s\S]*?\]\s*)?>\s*', '', svg, flags=re.IGNORECASE)

    replacements = {
        '#4285D3': body,
        '#3868AA': dark,
        '#192653': darker,
        '#7BA1D2': light,
    }
    for src, dst in replacements.items():
        svg = re.sub(src, dst, svg, flags=re.IGNORECASE)
    return svg

@dataclass
class Question:
    text: str
    choices: list[str]
    answer: int

@dataclass
class Player:
    id: str
    nickname: str
    team: str
    color: str
    x: float
    y: float
    direction: str = 'right'
    score: int = 0
    state: str = 'moving'
    battles_played: int = 0
    wins: int = 0
    draws: int = 0
    losses: int = 0
    correct_count: int = 0
    answer_count: int = 0
    treasure_score: int = 0
    treasure_correct_count: int = 0
    treasure_answer_count: int = 0
    ws: WebSocket | None = None
    questions: list[Question] = field(default_factory=list)
    last_move_at: float = 0.0
    reconnect_token: str = ''
    round_id: int = 1
    last_seen_at: float = field(default_factory=time.time)
    disconnected_at: float | None = None
    treasure_solved: set[str] = field(default_factory=set)
    treasure_results: dict[str, bool] = field(default_factory=dict)
    current_treasure_id: str = ''

@dataclass
class PendingParticipant:
    id: str
    nickname: str
    created_at: float = field(default_factory=time.time)
    last_seen_at: float = field(default_factory=time.time)

@dataclass
class BattleSide:
    player_id: str
    questions: list[Question]
    current_index: int = 0
    answers: list[dict[str, Any]] = field(default_factory=list)
    finished: bool = False

@dataclass
class Battle:
    id: str
    player_a: str
    player_b: str
    started_at: float
    side_a: BattleSide
    side_b: BattleSide
    status: str = 'active'

def make_room_state() -> dict[str, Any]:
    return {
        'settings': dict(DEFAULTS),
        'players': {},
        'pending_participants': {},
        'encounters': set(),
        'battles': {},
        'treasure_questions': [],
        'treasure_chests': [],
        'game_status': 'idle',
        # 같은 방에서 다음 게임을 준비할 때마다 증가합니다. 학생 브라우저에
        # 저장된 참가자 고유번호는 방 코드와 이 라운드 번호가 모두 맞을 때만
        # 기존 참가자로 복구됩니다.
        'round_id': 1,
        'game_started_at': None,
        'game_end_at': None,
        'countdown_end_at': None,
        'teacher_clients': set(),
        'logs': [],
        'team_scores': {t: 0 for t in TEAM_ORDER},
        'last_player_position_broadcast_at': 0.0,
        'last_teacher_position_broadcast_at': 0.0,
        'last_presence_sweep_at': 0.0,
        # Movement packets carry only players whose coordinates changed since
        # the previous broadcast. Separate queues preserve the lower teacher
        # refresh rate without losing updates.
        'pending_player_position_ids': set(),
        'pending_teacher_position_ids': set(),
        'state_revision': 0,
        'ai_reviews': {},
        'ai_review_meta': {},
        # 게임 종료 시점의 결과 스냅샷입니다.
        # 학생이 시상식 화면에서 나가도 최종 순위가 변하지 않도록 보관합니다.
        'final_results': None,
    }

rooms: dict[str, dict[str, Any]] = {}
default_state: dict[str, Any] = make_room_state()
current_room_code: contextvars.ContextVar[str] = contextvars.ContextVar('current_room_code', default='')

def get_room_state(code: str | None, create: bool = False) -> dict[str, Any] | None:
    room_code = normalize_room_code(code)
    if not room_code:
        return default_state if create else None
    if create and room_code not in rooms:
        room = make_room_state()
        room['settings']['room_code'] = room_code
        rooms[room_code] = room
    return rooms.get(room_code)

def bind_room(code: str | None, create: bool = False):
    room_code = normalize_room_code(code)
    if not room_code:
        return None
    if get_room_state(room_code, create=create) is None:
        return None
    return current_room_code.set(room_code)

def unbind_room(token) -> None:
    if token is not None:
        try:
            current_room_code.reset(token)
        except Exception:
            pass

def current_room_state() -> dict[str, Any]:
    code = current_room_code.get('')
    if code and code in rooms:
        return rooms[code]
    return default_state

class StateProxy:
    def _target(self) -> dict[str, Any]:
        return current_room_state()

    def __getitem__(self, key: str) -> Any:
        return self._target()[key]

    def __setitem__(self, key: str, value: Any) -> None:
        self._target()[key] = value

    def __contains__(self, key: str) -> bool:
        return key in self._target()

    def get(self, key: str, default: Any = None) -> Any:
        return self._target().get(key, default)

    def keys(self):
        return self._target().keys()

    def values(self):
        return self._target().values()

    def items(self):
        return self._target().items()

state = StateProxy()

def log(message: str, kind: str = 'system') -> None:
    now = time.strftime('%H:%M:%S')
    state['logs'].append({'time': now, 'message': message, 'kind': kind})
    state['logs'] = state['logs'][-200:]

def student_logs(limit: int = 30) -> list[dict[str, Any]]:
    return [row for row in state['logs'] if row.get('kind') == 'battle'][-limit:]

def allowed_teams() -> list[str]:
    if state['settings'].get('game_mode') != 'team':
        return []
    return TEAM_ORDER[: max(2, min(5, int(state['settings']['team_count'])))]

def new_room_code() -> str:
    alphabet = string.ascii_uppercase + string.digits
    for _ in range(2000):
        code = ''.join(random.choice(alphabet) for _ in range(4))
        if code not in rooms:
            return code
    return ''.join(random.choice(alphabet) for _ in range(6))[:4]

def reset_runtime(keep_room: bool = True) -> None:
    preserved = {}
    preserved_treasure_questions = [dict(q) for q in state.get('treasure_questions', [])] if keep_room else []
    if keep_room:
        for k in ['room_title', 'teacher_owner', 'room_code', 'game_mode', 'team_count', 'map_type', 'treasure_enabled', 'map_width', 'map_height', 'question_count', 'question_time_limit', 'total_game_time', 'score_win', 'score_draw', 'score_lose', 'player_speed', 'background_data_url']:
            preserved[k] = state['settings'].get(k, DEFAULTS[k])
    state['settings'] = dict(DEFAULTS)
    state['settings'].update(preserved)
    if not keep_room:
        state['round_id'] = 1
    else:
        state['round_id'] = max(1, int(state.get('round_id') or 1))
    state['treasure_questions'] = preserved_treasure_questions
    state['treasure_chests'] = []
    if state['settings'].get('treasure_enabled') and state.get('treasure_questions'):
        generate_treasure_chests()
    state['players'].clear()
    state['pending_participants'].clear()
    state['encounters'].clear()
    state['battles'].clear()
    state['game_status'] = 'lobby' if state['settings']['room_code'] else 'idle'
    state['game_started_at'] = None
    state['game_end_at'] = None
    state['countdown_end_at'] = None
    state['team_scores'] = {t: 0 for t in TEAM_ORDER}
    state['last_player_position_broadcast_at'] = 0.0
    state['last_teacher_position_broadcast_at'] = 0.0
    state['last_presence_sweep_at'] = 0.0
    state['pending_player_position_ids'] = set()
    state['pending_teacher_position_ids'] = set()
    state['state_revision'] = int(state.get('state_revision') or 0) + 1
    state['ai_reviews'] = {}
    state['ai_review_meta'] = {}
    state['final_results'] = None
    state['logs'] = []

def remaining_time() -> int:
    if state['game_status'] != 'running' or not state['game_end_at']:
        return max(0, int(state['settings']['total_game_time']))
    return max(0, int(state['game_end_at'] - time.time()))

def countdown_remaining() -> int:
    if state['game_status'] != 'countdown' or not state['countdown_end_at']:
        return 0
    return max(0, int(math.ceil(state['countdown_end_at'] - time.time())))

def team_rankings(*, use_snapshot: bool = True) -> list[dict[str, Any]]:
    # 게임 종료 후에는 학생이 나가도 시상식 결과가 흔들리지 않도록
    # 종료 당시 저장해 둔 스냅샷을 우선 사용합니다.
    final_results = state.get('final_results')
    if use_snapshot and state.get('game_status') == 'finished' and isinstance(final_results, dict):
        frozen = final_results.get('team_rankings')
        if isinstance(frozen, list):
            return [dict(row) for row in frozen]
    if state['settings'].get('game_mode') != 'team':
        return []
    rows = [{'team': t, 'score': state['team_scores'].get(t, 0)} for t in allowed_teams()]
    rows.sort(key=lambda x: (-x['score'], x['team']))
    for i, row in enumerate(rows, 1):
        row['rank'] = i
    return rows

def rankings(*, use_snapshot: bool = True) -> list[dict[str, Any]]:
    # 게임 종료 후에는 현재 접속 중인 플레이어 목록이 아니라
    # 종료 순간의 순위 스냅샷을 사용합니다.
    # 그래야 시상식에서 학생이 나가도 1,2,3위가 변하지 않습니다.
    final_results = state.get('final_results')
    if use_snapshot and state.get('game_status') == 'finished' and isinstance(final_results, dict):
        frozen = final_results.get('rankings')
        if isinstance(frozen, list):
            return [dict(row) for row in frozen]
    rows = sorted(state['players'].values(), key=lambda p: (-p.score, -p.correct_count, p.nickname.lower()))
    out = []
    for idx, p in enumerate(rows, 1):
        out.append({
            'rank': idx,
            'player_id': p.id,
            'nickname': p.nickname,
            'score': p.score,
            'team': p.team,
            'state': p.state,
            'color': p.color,
            'correct_count': p.correct_count,
            'answer_count': p.answer_count,
            'battles_played': p.battles_played,
            'wins': p.wins,
            'draws': p.draws,
            'losses': p.losses,
            'treasure_score': p.treasure_score,
            'treasure_correct_count': p.treasure_correct_count,
            'treasure_answer_count': p.treasure_answer_count,
        })
    return out

def get_public_player(player: Player) -> dict[str, Any]:
    battled_ids: list[str] = []
    for a_id, b_id in state['encounters']:
        if player.id == a_id:
            battled_ids.append(b_id)
        elif player.id == b_id:
            battled_ids.append(a_id)
    return {
        'id': player.id,
        'nickname': player.nickname,
        'team': player.team,
        'team_color': TEAM_COLORS.get(player.team, '#64748b'),
        'color': player.color,
        'x': player.x,
        'y': player.y,
        'direction': player.direction,
        'score': player.score,
        'state': player.state,
        'battles_played': player.battles_played,
        'correct_count': player.correct_count,
        'answer_count': player.answer_count,
        'treasure_score': player.treasure_score,
        'treasure_correct_count': player.treasure_correct_count,
        'treasure_answer_count': player.treasure_answer_count,
        'treasure_solved_ids': sorted(list(player.treasure_solved)),
        'treasure_results': dict(getattr(player, 'treasure_results', {})),
        'battled_ids': battled_ids,
        'connected': bool(player.ws),
    }

def battle_progress_payload() -> list[dict[str, Any]]:
    rows = []
    for b in state['battles'].values():
        if b.status != 'active':
            continue
        pa = state['players'].get(b.player_a)
        pb = state['players'].get(b.player_b)
        if not pa or not pb:
            continue
        rows.append({
            'battle_id': b.id,
            'players': [pa.nickname, pb.nickname],
            # ids let the map draw a link between the two characters that are
            # actually fighting, instead of guessing from proximity
            'player_ids': [pa.id, pb.id],
            'progress': max(b.side_a.current_index, b.side_b.current_index),
            'total': max(len(b.side_a.questions), len(b.side_b.questions)),
        })
    return rows

_ws_send_locks: dict[int, asyncio.Lock] = {}

def release_ws_resources(ws: WebSocket) -> None:
    _ws_send_locks.pop(id(ws), None)

async def safe_send(ws: WebSocket, payload: dict[str, Any]) -> bool:
    """Serialize writes per socket so state and event messages never overlap."""
    lock = _ws_send_locks.setdefault(id(ws), asyncio.Lock())
    try:
        async with lock:
            await ws.send_json(payload)
        return True
    except Exception:
        return False

def room_payload() -> dict[str, Any]:
    return {
        'title': state['settings']['room_title'],
        'round_id': int(state.get('round_id') or 1),
        'owner': state['settings'].get('teacher_owner', ''),
        'code': state['settings']['room_code'],
        'game_mode': state['settings'].get('game_mode', 'solo'),
        'team_count': state['settings']['team_count'],
        'map_type': state['settings'].get('map_type', 'open'),
        'map_label': map_label(),
    }

def student_state_payload() -> dict[str, Any]:
    """State required by player screens, excluding teacher-only monitoring data."""
    return {
        'type': 'state',
        'revision': int(state.get('state_revision') or 0),
        'room': room_payload(),
        'players': [get_public_player(p) for p in state['players'].values()],
        'rankings': rankings(),
        'team_rankings': team_rankings(),
        'battles': battle_progress_payload(),
        'settings': state['settings'],
        'game_status': state['game_status'],
        'round_id': int(state.get('round_id') or 1),
        'remaining_time': remaining_time(),
        'countdown_remaining': countdown_remaining(),
        'map_walls': get_map_walls(),
        'treasure_chests': list(state.get('treasure_chests', [])),
        'student_logs': student_logs(30),
    }

def full_payload(base_payload: dict[str, Any] | None = None) -> dict[str, Any]:
    """Complete teacher/admin state, optionally reusing the player payload."""
    payload = dict(base_payload) if base_payload is not None else student_state_payload()
    payload.update({
        'participants': participants_payload(),
        'unsubmitted_count': unsubmitted_count(),
        'team_counts': team_counts_payload(),
        'treasure_summary': treasure_summary_payload(),
        'logs': state['logs'][-30:],
        'ai_reviews': list(state.get('ai_reviews', {}).values()),
        'ai_review_meta': state.get('ai_review_meta', {}),
    })
    return payload

def position_payload(player_ids: set[str] | None = None) -> dict[str, Any]:
    selected_ids = player_ids if player_ids is not None else set(state['players'])
    return {
        'type': 'positions',
        # Only changed players are included. The browser merges these rows into
        # its current state, which greatly reduces Render bandwidth at 20-30 users.
        'players': [
            {
                'id': p.id,
                'x': round(float(p.x), 1),
                'y': round(float(p.y), 1),
                'direction': p.direction,
                'state': p.state,
            }
            for player_id in selected_ids
            if (p := state['players'].get(player_id)) is not None
        ],
        'remaining_time': remaining_time(),
    }

def cancel_active_sessions_for_player(player_id: str) -> list[str]:
    """Cancel only unfinished interactions so a reconnect never freezes classmates."""
    player = state['players'].get(player_id)
    if not player:
        return []
    opponent_ids: list[str] = []
    for battle in list(state['battles'].values()):
        if player_id not in {battle.player_a, battle.player_b} or battle.status != 'active':
            continue
        battle.status = 'cancelled'
        pair = tuple(sorted([battle.player_a, battle.player_b]))
        state['encounters'].discard(pair)
        opponent_id = battle.player_b if battle.player_a == player_id else battle.player_a
        opponent = state['players'].get(opponent_id)
        if opponent:
            if opponent.state == 'battling':
                opponent.state = 'moving'
            opponent_ids.append(opponent_id)
    # A treasure question is private to this student. It may be attempted again
    # after reconnecting because no result was confirmed before the disconnect.
    player.current_treasure_id = ''
    if player.state == 'battling':
        player.state = 'moving'
    return opponent_ids

def remove_player_record(player_id: str, reason: str = '') -> Player | None:
    """Remove one participant without leaving broken battle references behind."""
    player = state['players'].get(player_id)
    if not player:
        return None
    cancel_active_sessions_for_player(player_id)
    state['encounters'] = {pair for pair in state['encounters'] if player_id not in pair}
    state['pending_player_position_ids'].discard(player_id)
    state['pending_teacher_position_ids'].discard(player_id)
    removed = state['players'].pop(player_id, None)
    if removed and reason:
        log(f'{removed.nickname} {reason}')
    return removed

async def mark_player_disconnected(player_id: str, ws: WebSocket, reason: str, now: float | None = None) -> bool:
    """Hide a disconnected student from live counts while keeping a short resume record."""
    player = state['players'].get(player_id)
    if not player or player.ws is not ws:
        return False
    opponent_ids = cancel_active_sessions_for_player(player_id)
    player.ws = None
    player.disconnected_at = float(now or time.time())
    player.last_move_at = player.disconnected_at
    for opponent_id in opponent_ids:
        await send_to_player(opponent_id, {
            'type': 'battle_cancelled',
            'message': '상대의 연결이 끊겨 진행 중이던 배틀이 취소되었습니다.',
        })
    log(f'{player.nickname} {reason}')
    return True

def cleanup_stale_pending_participants(now: float | None = None) -> bool:
    current = float(now or time.time())
    stale_ids = [
        pending_id
        for pending_id, pending in list(state['pending_participants'].items())
        if current - float(getattr(pending, 'last_seen_at', pending.created_at) or pending.created_at) > PENDING_PRESENCE_TIMEOUT_SECONDS
    ]
    for pending_id in stale_ids:
        pending = state['pending_participants'].pop(pending_id, None)
        if pending:
            log(f'{pending.nickname} 문제 입력 화면 연결 종료 - 미제출자에서 제외')
    return bool(stale_ids)

def cleanup_stale_disconnected_players(now: float | None = None) -> bool:
    current = float(now or time.time())
    stale_ids = [
        player_id
        for player_id, player in list(state['players'].items())
        if player.ws is None
        and player.disconnected_at is not None
        and current - float(player.disconnected_at) > DISCONNECT_GRACE_SECONDS
    ]
    for player_id in stale_ids:
        remove_player_record(player_id, '재접속 시간 초과 - 퇴장 처리')
    return bool(stale_ids)

def cleanup_local_presence_records(now: float | None = None) -> bool:
    current = float(now or time.time())
    return cleanup_stale_pending_participants(current) | cleanup_stale_disconnected_players(current)

async def sweep_player_presence(now: float | None = None) -> bool:
    """Expire zombie sockets that no longer send browser heartbeats."""
    current = float(now or time.time())
    changed = False
    stale_connected: list[tuple[str, WebSocket]] = []
    for player_id, player in list(state['players'].items()):
        if player.ws is None:
            continue
        last_seen = float(getattr(player, 'last_seen_at', 0.0) or 0.0)
        if last_seen and current - last_seen > PRESENCE_TIMEOUT_SECONDS:
            stale_connected.append((player_id, player.ws))
    for player_id, ws in stale_connected:
        if await mark_player_disconnected(player_id, ws, '응답 없음 - 현재 참가자에서 제외', current):
            # No heartbeat has been seen for an entire grace window already, so
            # there is no benefit in retaining this zombie identity any longer.
            remove_player_record(player_id)
            changed = True
        try:
            await ws.close(code=1001, reason='presence timeout')
        except Exception:
            pass
    return cleanup_local_presence_records(current) | changed

async def broadcast_state() -> None:
    cleanup_local_presence_records()
    state['state_revision'] = int(state.get('state_revision') or 0) + 1
    student_payload = student_state_payload()
    teacher_payload = full_payload(student_payload)
    sends = [safe_send(p.ws, student_payload) for p in list(state['players'].values()) if p.ws]
    sends.extend(safe_send(ws, teacher_payload) for ws in list(state['teacher_clients']))
    if sends:
        await asyncio.gather(*sends, return_exceptions=True)

async def broadcast_positions(changed_player_id: str, now: float | None = None) -> None:
    """Broadcast compact coordinate deltas at separate player/teacher rates."""
    if changed_player_id:
        state['pending_player_position_ids'].add(changed_player_id)
        state['pending_teacher_position_ids'].add(changed_player_id)
    current = float(now or time.time())
    due_players = current - float(state.get('last_player_position_broadcast_at') or 0.0) >= PLAYER_POSITION_BROADCAST_INTERVAL
    due_teachers = current - float(state.get('last_teacher_position_broadcast_at') or 0.0) >= TEACHER_POSITION_BROADCAST_INTERVAL
    sends = []
    if due_players and state['pending_player_position_ids']:
        changed_ids = set(state['pending_player_position_ids'])
        state['pending_player_position_ids'].clear()
        state['last_player_position_broadcast_at'] = current
        payload = position_payload(changed_ids)
        sends.extend(safe_send(p.ws, payload) for p in list(state['players'].values()) if p.ws)
    if due_teachers and state['pending_teacher_position_ids']:
        changed_ids = set(state['pending_teacher_position_ids'])
        state['pending_teacher_position_ids'].clear()
        state['last_teacher_position_broadcast_at'] = current
        payload = position_payload(changed_ids)
        sends.extend(safe_send(ws, payload) for ws in list(state['teacher_clients']))
    if sends:
        await asyncio.gather(*sends, return_exceptions=True)

async def send_to_player(player_id: str, payload: dict[str, Any]) -> None:
    p = state['players'].get(player_id)
    if p and p.ws:
        await safe_send(p.ws, payload)

def map_label() -> str:
    base = '미로형 맵' if state['settings'].get('map_type') == 'maze' else '오픈 스퀘어'
    if state['settings'].get('treasure_enabled'):
        return base + ' + 보물상자'
    return base

def get_map_walls() -> list[dict[str, float]]:
    if state['settings'].get('map_type') != 'maze':
        return []
    w = int(state['settings']['map_width'])
    h = int(state['settings']['map_height'])

    # PPT로 전달된 참고안처럼, 맵 전체에 정사각형 장애물을 규칙적으로 배치한다.
    # 길이 완전히 막히지 않도록 각 블록 사이 간격을 충분히 두고,
    # 현재 오픈맵과 잘 어울리도록 부드러운 밝은 블루 계열 오브젝트로 렌더링한다.
    cols = 7
    rows = 4
    block = max(29, round(min(w * 0.055, h * 0.11) * 0.85))
    margin_x = max(32, round(w * 0.11))
    margin_y = max(24, round(h * 0.12))
    gap_x = max(26, (w - (margin_x * 2) - (block * cols)) / max(1, cols - 1))
    gap_y = max(24, (h - (margin_y * 2) - (block * rows)) / max(1, rows - 1))

    walls: list[dict[str, float]] = []
    for row in range(rows):
        for col in range(cols):
            x = margin_x + col * (block + gap_x)
            y = margin_y + row * (block + gap_y)
            walls.append({'x': round(x, 2), 'y': round(y, 2), 'w': float(block), 'h': float(block)})
    return walls

def collides_with_walls(x: float, y: float, size: float = 14) -> bool:
    if state['settings'].get('map_type') != 'maze':
        return False
    left = x - size
    top = y - size
    right = x + size
    bottom = y + size
    for wall in get_map_walls():
        if right > wall['x'] and left < wall['x'] + wall['w'] and bottom > wall['y'] and top < wall['y'] + wall['h']:
            return True
    return False

def normalize_treasure_questions(raw_items: Any) -> list[dict[str, Any]]:
    if not isinstance(raw_items, list):
        return []
    questions: list[dict[str, Any]] = []
    for idx, item in enumerate(raw_items[:12], start=1):
        if not isinstance(item, dict):
            continue
        text = clean_text(item.get('text'), MAX_QUESTION_TEXT_LEN)
        raw_choices = item.get('choices') if isinstance(item.get('choices'), list) else []
        choices = [clean_text(choice, MAX_CHOICE_TEXT_LEN) for choice in raw_choices[:4]]
        answer = clamp_int(item.get('answer'), 0, 0, 3)
        score = clamp_int(item.get('score'), 5, 1, 50)
        if text and len(choices) == 4 and all(choices) and 0 <= answer < 4:
            questions.append({
                'id': f'treasure_{len(questions) + 1}',
                'text': text,
                'choices': choices,
                'answer': answer,
                'score': score,
                'index': len(questions) + 1,
            })
    return questions

def point_near_treasure(x: float, y: float, min_distance: float = 54) -> bool:
    for chest in state.get('treasure_chests', []):
        if math.dist((x, y), (float(chest.get('x', 0)), float(chest.get('y', 0)))) < min_distance:
            return True
    return False

def generate_treasure_chests() -> None:
    state['treasure_chests'] = []
    if not state['settings'].get('treasure_enabled'):
        return
    questions = state.get('treasure_questions', [])
    if not questions:
        return
    w = int(state['settings']['map_width'])
    h = int(state['settings']['map_height'])
    chests: list[dict[str, Any]] = []
    for idx, question in enumerate(questions, start=1):
        placed = False
        for _ in range(140):
            x = random.randint(58, max(64, w - 58))
            y = random.randint(58, max(64, h - 58))
            if collides_with_walls(x, y, 22):
                continue
            if any(math.dist((x, y), (c['x'], c['y'])) < 86 for c in chests):
                continue
            chests.append({'id': question['id'], 'index': idx, 'x': float(x), 'y': float(y), 'score': int(question.get('score', 5))})
            placed = True
            break
        if not placed:
            # Fallback grid position that still keeps the feature usable.
            x = min(w - 58, 70 + ((idx - 1) % 4) * 110)
            y = min(h - 58, 70 + ((idx - 1) // 4) * 95)
            chests.append({'id': question['id'], 'index': idx, 'x': float(x), 'y': float(y), 'score': int(question.get('score', 5))})
    state['treasure_chests'] = chests

def player_has_submitted(player: Player) -> bool:
    required = max(1, int(state['settings'].get('question_count') or 1))
    return len(getattr(player, 'questions', [])) == required

def pending_is_active(pending: PendingParticipant, now: float | None = None) -> bool:
    current = float(now or time.time())
    return current - float(getattr(pending, 'last_seen_at', pending.created_at) or pending.created_at) <= PENDING_PRESENCE_TIMEOUT_SECONDS

def connected_players() -> list[Player]:
    return [p for p in state['players'].values() if p.ws is not None]

def treasure_summary_payload() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    questions = {q.get('id'): q for q in state.get('treasure_questions', [])}
    # 보물상자 분모는 현재 실제로 연결된 학생만 사용합니다. 나간 학생이
    # 4/8명 같은 현황에 계속 남아 교사를 혼동시키지 않도록 합니다.
    players = connected_players()
    for chest in state.get('treasure_chests', []):
        cid = chest.get('id')
        solved = sum(1 for p in players if cid in getattr(p, 'treasure_solved', set()))
        correct = sum(1 for p in players if bool(getattr(p, 'treasure_results', {}).get(cid)))
        out.append({
            'id': cid,
            'index': chest.get('index'),
            'score': chest.get('score'),
            'solved_count': solved,
            'correct_count': correct,
            'player_count': len(players),
            'question': questions.get(cid, {}).get('text', ''),
        })
    return out

def participants_payload() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    now = time.time()
    for pending in state['pending_participants'].values():
        if pending_is_active(pending, now):
            rows.append({'id': pending.id, 'nickname': pending.nickname, 'team': '', 'submitted': False,
                         'connected': True, 'color': '', 'pending': True})
    for p in state['players'].values():
        if p.ws is None:
            continue
        rows.append({
            'id': p.id,
            'nickname': p.nickname,
            'team': p.team,
            'submitted': player_has_submitted(p),
            'connected': True,
            'color': p.color,
            'pending': False,
        })
    rows.sort(key=lambda x: (not x['submitted'], x['nickname'].lower()))
    return rows

def team_counts_payload() -> list[dict[str, Any]]:
    if state['settings'].get('game_mode') != 'team':
        return []
    rows = []
    for team in allowed_teams():
        count = sum(1 for p in state['players'].values() if p.ws is not None and p.team == team)
        rows.append({'team': team, 'count': count})
    return rows

def unsubmitted_count() -> int:
    now = time.time()
    pending_count = sum(1 for p in state['pending_participants'].values() if pending_is_active(p, now))
    player_count = sum(1 for p in state['players'].values() if p.ws is not None and not player_has_submitted(p))
    return pending_count + player_count

def random_spawn() -> tuple[float, float]:
    w = int(state['settings']['map_width'])
    h = int(state['settings']['map_height'])
    for _ in range(50):
        x = random.randint(50, max(60, w - 50))
        y = random.randint(50, max(60, h - 50))
        if collides_with_walls(x, y):
            continue
        if point_near_treasure(x, y, 60):
            continue
        if all(math.dist((x, y), (p.x, p.y)) > 70 for p in state['players'].values()):
            return x, y
    return 60, 60

def can_battle(a: Player, b: Player) -> bool:
    if not a.ws or not b.ws:
        return False
    if a.id == b.id:
        return False
    if state['settings'].get('game_mode') == 'team' and a.team == b.team:
        return False
    if a.state == 'battling' or b.state == 'battling':
        return False
    if state['game_status'] != 'running':
        return False
    if tuple(sorted([a.id, b.id])) in state['encounters']:
        return False
    if not a.questions or not b.questions:
        return False
    return True

def possible_battle_pairs() -> set[tuple[str, str]]:
    players = [p for p in state['players'].values() if p.questions and p.ws]
    pairs: set[tuple[str, str]] = set()
    team_mode = state['settings'].get('game_mode') == 'team'
    for i, a in enumerate(players):
        for b in players[i + 1:]:
            if team_mode and a.team == b.team:
                continue
            pairs.add(tuple(sorted([a.id, b.id])))
    return pairs

def has_active_battles() -> bool:
    return any(b.status == 'active' for b in state['battles'].values())

async def maybe_auto_end_all_battles_complete() -> None:
    if state['game_status'] != 'running':
        return
    if has_active_battles():
        return
    possible = possible_battle_pairs()
    has_treasure = bool(state['settings'].get('treasure_enabled') and state.get('treasure_chests'))
    if possible:
        completed = {pair for pair in state['encounters'] if pair in possible}
        if len(completed) < len(possible):
            return
    elif not has_treasure:
        return
    if has_treasure:
        connected_players = [p for p in state['players'].values() if p.ws]
        required = len(state.get('treasure_chests', []))
        if connected_players and any(len(getattr(p, 'treasure_solved', set())) < required for p in connected_players):
            return
    log('모든 가능한 배틀/보물상자 완료 - 자동 종료')
    await end_game('all_tasks_complete')

async def auto_end_after_results_delay() -> None:
    # Let the last battle result briefly show before moving everyone to the ceremony.
    await asyncio.sleep(2.8)
    await maybe_auto_end_all_battles_complete()

def pick_questions_no_repeat(source: list[Question], count: int) -> list[Question]:
    if not source:
        return []
    return random.sample(source, min(count, len(source)))

async def try_collisions_for(player: Player) -> None:
    if player.state == 'battling':
        return
    for other in state['players'].values():
        if not can_battle(player, other):
            continue
        if math.dist((player.x, player.y), (other.x, other.y)) <= 28:
            await start_battle(player, other)
            return

async def start_battle(a: Player, b: Player) -> None:
    count = int(state['settings']['question_count'])
    if len(a.questions) < count or len(b.questions) < count:
        return
    state['encounters'].add(tuple(sorted([a.id, b.id])))
    a.state = 'battling'
    b.state = 'battling'
    battle_id = str(uuid.uuid4())
    battle = Battle(
        id=battle_id,
        player_a=a.id,
        player_b=b.id,
        started_at=time.time(),
        side_a=BattleSide(player_id=a.id, questions=pick_questions_no_repeat(b.questions, count)),
        side_b=BattleSide(player_id=b.id, questions=pick_questions_no_repeat(a.questions, count)),
    )
    state['battles'][battle_id] = battle
    log(f'{a.nickname} vs {b.nickname} 배틀', 'battle')
    await send_to_player(a.id, {'type': 'battle_intro', 'me': a.nickname, 'opponent': b.nickname})
    await send_to_player(b.id, {'type': 'battle_intro', 'me': b.nickname, 'opponent': a.nickname})
    await broadcast_state()
    await asyncio.sleep(0.9)
    await send_battle_question(battle, a.id)
    await send_battle_question(battle, b.id)
    await broadcast_state()

async def send_battle_question(battle: Battle, player_id: str) -> None:
    side = battle.side_a if battle.side_a.player_id == player_id else battle.side_b
    if side.current_index >= len(side.questions):
        side.finished = True
        await maybe_finish_battle(battle)
        return
    q = side.questions[side.current_index]
    opponent_id = battle.player_b if player_id == battle.player_a else battle.player_a
    await send_to_player(player_id, {
        'type': 'battle_question',
        'battle_id': battle.id,
        'index': side.current_index + 1,
        'total': len(side.questions),
        'time_limit': int(state['settings']['question_time_limit']),
        'question': {'text': q.text, 'choices': q.choices},
        'opponent': state['players'][opponent_id].nickname,
        'room_title': state['settings']['room_title'],
    })
    asyncio.create_task(question_timeout(battle.id, player_id, side.current_index))

async def question_timeout(battle_id: str, player_id: str, expected_index: int) -> None:
    await asyncio.sleep(int(state['settings']['question_time_limit']))
    battle = state['battles'].get(battle_id)
    if not battle or battle.status != 'active':
        return
    side = battle.side_a if battle.side_a.player_id == player_id else battle.side_b
    if side.current_index != expected_index:
        return
    side.answers.append({'selected': None, 'correct': False, 'time_used': int(state['settings']['question_time_limit'])})
    player = state['players'].get(player_id)
    if player:
        player.answer_count += 1
    side.current_index += 1
    await send_to_player(player_id, {'type': 'battle_feedback', 'correct': False, 'selected': None, 'timed_out': True})
    await send_battle_question(battle, player_id)
    await broadcast_state()

def get_treasure_question(chest_id: str) -> dict[str, Any] | None:
    for q in state.get('treasure_questions', []):
        if q.get('id') == chest_id:
            return q
    return None

def get_treasure_chest(chest_id: str) -> dict[str, Any] | None:
    for chest in state.get('treasure_chests', []):
        if chest.get('id') == chest_id:
            return chest
    return None

async def try_treasure_for(player: Player) -> None:
    if not state['settings'].get('treasure_enabled') or player.state == 'battling' or state['game_status'] != 'running':
        return
    for chest in state.get('treasure_chests', []):
        chest_id = str(chest.get('id') or '')
        if not chest_id or chest_id in player.treasure_solved:
            continue
        if math.dist((player.x, player.y), (float(chest.get('x', 0)), float(chest.get('y', 0)))) <= 34:
            await start_treasure_question(player, chest_id)
            return

async def start_treasure_question(player: Player, chest_id: str) -> None:
    question = get_treasure_question(chest_id)
    chest = get_treasure_chest(chest_id)
    if not question or not chest or chest_id in player.treasure_solved:
        return
    player.state = 'battling'
    player.current_treasure_id = chest_id
    await send_to_player(player.id, {
        'type': 'treasure_question',
        'chest_id': chest_id,
        'index': int(chest.get('index') or question.get('index') or 1),
        'score': int(question.get('score') or chest.get('score') or 2),
        'time_limit': int(state['settings']['question_time_limit']),
        'question': {'text': question['text'], 'choices': question['choices']},
    })
    log(f'{player.nickname} 보물상자 {chest.get("index", "")} 문제 도전', 'treasure')
    await broadcast_state()
    asyncio.create_task(treasure_timeout(player.id, chest_id))

async def treasure_timeout(player_id: str, chest_id: str) -> None:
    await asyncio.sleep(int(state['settings']['question_time_limit']))
    player = state['players'].get(player_id)
    if not player or player.state != 'battling' or player.current_treasure_id != chest_id:
        return
    await finish_treasure_question(player, chest_id, None, timed_out=True, time_used=int(state['settings']['question_time_limit']))

async def finish_treasure_question(player: Player, chest_id: str, selected: int | None, timed_out: bool = False, time_used: float = 0.0) -> None:
    question = get_treasure_question(chest_id)
    chest = get_treasure_chest(chest_id)
    if not question or chest_id in player.treasure_solved:
        player.state = 'moving'
        player.current_treasure_id = ''
        return
    correct = (selected is not None and int(selected) == int(question.get('answer', -1)))
    points = int(question.get('score') or chest.get('score') or 2) if correct else 0
    player.treasure_solved.add(chest_id)
    player.treasure_results[chest_id] = bool(correct)
    player.treasure_answer_count += 1
    if correct:
        player.treasure_correct_count += 1
        player.treasure_score += points
        player.score += points
        if state['settings'].get('game_mode') == 'team' and player.team:
            state['team_scores'][player.team] += points
    player.state = 'moving'
    player.current_treasure_id = ''
    await send_to_player(player.id, {'type': 'battle_feedback', 'correct': correct, 'selected': selected, 'timed_out': timed_out})
    await send_to_player(player.id, {
        'type': 'treasure_result',
        'correct': correct,
        'timed_out': timed_out,
        'points': points,
        'score': player.score,
        'chest_index': int(chest.get('index') or question.get('index') or 1),
        'answer_text': question['choices'][int(question.get('answer', 0))],
    })
    if correct:
        log(f'{player.nickname} 보물상자 {chest.get("index", "")} 정답 +{points}점', 'treasure')
    else:
        log(f'{player.nickname} 보물상자 {chest.get("index", "")} 오답/시간초과', 'treasure')
    await broadcast_state()
    await maybe_auto_end_all_battles_complete()

async def maybe_finish_battle(battle: Battle) -> None:
    if not (battle.side_a.finished and battle.side_b.finished) or battle.status != 'active':
        return
    battle.status = 'finished'
    a = state['players'][battle.player_a]
    b = state['players'][battle.player_b]
    a_correct = sum(1 for ans in battle.side_a.answers if ans['correct'])
    b_correct = sum(1 for ans in battle.side_b.answers if ans['correct'])
    a.battles_played += 1
    b.battles_played += 1
    team_mode = state['settings'].get('game_mode') == 'team'
    if a_correct > b_correct:
        a.score += int(state['settings']['score_win'])
        b.score += int(state['settings']['score_lose'])
        if team_mode:
            state['team_scores'][a.team] += int(state['settings']['score_win'])
            state['team_scores'][b.team] += int(state['settings']['score_lose'])
        a.wins += 1
        b.losses += 1
        a_result, b_result = 'win', 'lose'
        result_text = f'{a.nickname} 승리 / {b.nickname} 패배'
    elif b_correct > a_correct:
        a.score += int(state['settings']['score_lose'])
        b.score += int(state['settings']['score_win'])
        if team_mode:
            state['team_scores'][a.team] += int(state['settings']['score_lose'])
            state['team_scores'][b.team] += int(state['settings']['score_win'])
        a.losses += 1
        b.wins += 1
        a_result, b_result = 'lose', 'win'
        result_text = f'{b.nickname} 승리 / {a.nickname} 패배'
    else:
        a.score += int(state['settings']['score_draw'])
        b.score += int(state['settings']['score_draw'])
        if team_mode:
            state['team_scores'][a.team] += int(state['settings']['score_draw'])
            state['team_scores'][b.team] += int(state['settings']['score_draw'])
        a.draws += 1
        b.draws += 1
        a_result = b_result = 'draw'
        result_text = f'{a.nickname} / {b.nickname} 무승부'
    a.state = 'moving'
    b.state = 'moving'
    log(result_text, 'battle')
    await send_to_player(a.id, {'type': 'battle_result', 'result': a_result, 'opponent': b.nickname, 'my_correct': a_correct, 'opponent_correct': b_correct, 'my_score': a.score})
    await send_to_player(b.id, {'type': 'battle_result', 'result': b_result, 'opponent': a.nickname, 'my_correct': b_correct, 'opponent_correct': a_correct, 'my_score': b.score})
    await broadcast_state()
    asyncio.create_task(auto_end_after_results_delay())

def build_game_end_payload() -> dict[str, Any]:
    # A previous round's frozen results may still exist when the teacher starts
    # another round in the same room.  The new snapshot must always be built
    # from the players and scores that exist *now*, never from the old snapshot.
    ranked = rankings(use_snapshot=False)
    ranked_teams = team_rankings(use_snapshot=False)
    best_correct_player = max(state['players'].values(), key=lambda p: (p.correct_count, -p.answer_count, p.nickname), default=None)
    most_battles_player = max(state['players'].values(), key=lambda p: (p.battles_played, p.correct_count, p.nickname), default=None)
    return {
        'type': 'game_end',
        'room_title': state['settings'].get('room_title', DEFAULTS['room_title']),
        'game_mode': state['settings'].get('game_mode', 'solo'),
        'rankings': ranked,
        'team_rankings': ranked_teams,
        'logs': student_logs(100),
        'player_stats': [
            {
                'nickname': p.nickname,
                'team': p.team,
                'score': p.score,
                'correct_count': p.correct_count,
                'answer_count': p.answer_count,
                'battles_played': p.battles_played,
                'wins': p.wins,
                'draws': p.draws,
                'losses': p.losses,
                'treasure_score': p.treasure_score,
                'treasure_correct_count': p.treasure_correct_count,
                'treasure_answer_count': p.treasure_answer_count,
                'color': p.color,
            } for p in sorted(state['players'].values(), key=lambda p: (-p.score, -p.correct_count, p.nickname.lower()))
        ],
        'best_correct': ({'nickname': best_correct_player.nickname, 'correct_count': best_correct_player.correct_count} if best_correct_player else None),
        'most_battles': ({'nickname': most_battles_player.nickname, 'battles_played': most_battles_player.battles_played} if most_battles_player else None),
        'winner_team': (ranked_teams[0] if ranked_teams else None),
        'score_rule': {
            'win': int(state['settings'].get('score_win', DEFAULTS['score_win'])),
            'draw': int(state['settings'].get('score_draw', DEFAULTS['score_draw'])),
            'lose': int(state['settings'].get('score_lose', DEFAULTS['score_lose'])),
        },
    }

async def end_game(triggered_by: str = 'system') -> None:
    if state['game_status'] == 'finished':
        return
    # Discard any older round snapshot before constructing this round's result.
    # This also protects the "continue in the same room" flow where a new
    # student can join after the previous ceremony.
    state['final_results'] = None
    state['game_status'] = 'finished'
    log(f'게임 종료 ({triggered_by})')
    payload = build_game_end_payload()
    # 종료 시점 결과를 고정합니다. 이후 학생이 퇴장/접속 종료해도
    # 교사/학생 시상식과 순위표는 이 스냅샷을 기준으로 유지됩니다.
    state['final_results'] = json.loads(json.dumps(payload, ensure_ascii=False))
    for p in list(state['players'].values()):
        if p.ws:
            await safe_send(p.ws, payload)
    for ws in list(state['teacher_clients']):
        await safe_send(ws, payload)
    await broadcast_state()

async def game_timer_loop() -> None:
    while True:
        await asyncio.sleep(1)
        for room_code in list(rooms.keys()):
            token = bind_room(room_code)
            if token is None:
                continue
            try:
                current = time.time()
                presence_changed = False
                if current - float(state.get('last_presence_sweep_at') or 0.0) >= PRESENCE_SWEEP_INTERVAL_SECONDS:
                    state['last_presence_sweep_at'] = current
                    presence_changed = await sweep_player_presence(current)
                if state['game_status'] == 'countdown':
                    if countdown_remaining() <= 0:
                        state['game_status'] = 'running'
                        state['game_started_at'] = current
                        state['game_end_at'] = current + int(state['settings']['total_game_time'])
                        state['countdown_end_at'] = None
                        log('게임 시작')
                        await broadcast_state()
                    else:
                        await broadcast_state()
                elif state['game_status'] == 'running':
                    if remaining_time() <= 0:
                        await end_game('timer')
                    else:
                        await maybe_auto_end_all_battles_complete()
                        if state['game_status'] == 'running':
                            await broadcast_state()
                elif presence_changed:
                    # 대기실/시상식 중에도 30초 상태 점검 결과를 교사 화면에 반영합니다.
                    await broadcast_state()
            finally:
                unbind_room(token)

@app.get('/api/access_info')
async def access_info(request: Request, code: str = '') -> JSONResponse:
    room_code = normalize_room_code(code)
    base_url = get_network_base_url(request)
    student_url = f'{base_url}/?code={room_code}' if room_code else f'{base_url}/'
    return JSONResponse({
        'base_url': base_url,
        'lan_ip': get_lan_ip(),
        'student_url': student_url,
        'teacher_url': f'{base_url}/teacher',
        'room_code': room_code,
    })

def _request_client_host(request: Request) -> str:
    return str(request.client.host if request.client else '')

def _system_diagnostics(room_code: str = '') -> dict[str, Any]:
    base = runtime_settings.diagnostics_base()
    active_rooms = [room for room in rooms.values() if room.get('settings', {}).get('room_code')]
    player_connections = sum(
        1
        for room in active_rooms
        for player in room.get('players', {}).values()
        if getattr(player, 'ws', None)
    )
    teacher_connections = sum(len(room.get('teacher_clients', set())) for room in active_rooms)
    selected = get_room_state(room_code) if room_code else None
    base.update({
        'rooms': len(active_rooms),
        'player_connections': player_connections,
        'teacher_connections': teacher_connections,
        'websocket_ok': True,
        'music_assets': {
            'wait': (STATIC_DIR / 'rm_wait_sound.mp3').exists(),
            'main': (STATIC_DIR / 'rm_main_sound.mp3').exists(),
            'win': (STATIC_DIR / 'rm_win_sound.mp3').exists(),
        },
        'selected_room': {
            'code': room_code,
            'status': selected.get('game_status') if selected else 'none',
            'players': len(selected.get('players', {})) if selected else 0,
        },
    })
    return base

@app.get('/api/system/status')
async def system_status(request: Request, room: str = '') -> JSONResponse:
    room_code = normalize_room_code(room)
    payload = _system_diagnostics(room_code)
    payload['local_settings_allowed'] = local_settings_allowed(_request_client_host(request))
    # Do not disclose a local Windows user directory to remote browser clients.
    if not payload['local_settings_allowed']:
        payload['data_dir'] = ''
        payload['ip_candidates'] = []
    return JSONResponse({'ok': True, **payload})

@app.get('/api/system/ai_settings')
async def get_ai_settings(request: Request) -> JSONResponse:
    allowed = local_settings_allowed(_request_client_host(request))
    return JSONResponse({
        'ok': True,
        'editable': allowed,
        'runtime': runtime_settings.mode,
        'ai': runtime_settings.ai_status(),
        'message': '' if allowed else 'Windows/설계자 로컬 화면에서는 API 키를 직접 입력할 수 있고, Render에서는 환경변수 GEMINI_API_KEY를 사용합니다.',
    })

@app.post('/api/system/ai_settings')
async def set_ai_settings(request: Request, payload: dict[str, Any]) -> JSONResponse:
    if not local_settings_allowed(_request_client_host(request)):
        return JSONResponse({'ok': False, 'message': 'API 키 입력은 서버 PC의 로컬 교사 화면에서만 허용됩니다.'}, status_code=403)
    api_key_value = payload.get('api_key')
    api_key = None if api_key_value is None else clean_text(api_key_value, 500)
    model = clean_text(payload.get('model'), 100) or runtime_settings.model()
    persist = bool(payload.get('persist'))
    try:
        status = runtime_settings.configure_ai(api_key, model, persist=persist)
    except (ValueError, RuntimeError, OSError) as exc:
        return JSONResponse({'ok': False, 'message': str(exc), 'ai': runtime_settings.ai_status()}, status_code=400)
    return JSONResponse({'ok': True, 'message': 'AI 설정을 적용했습니다.', 'ai': status})

@app.delete('/api/system/ai_settings')
async def clear_ai_settings(request: Request) -> JSONResponse:
    if not local_settings_allowed(_request_client_host(request)):
        return JSONResponse({'ok': False, 'message': 'API 키 삭제는 서버 PC의 로컬 교사 화면에서만 허용됩니다.'}, status_code=403)
    status = runtime_settings.clear_ai_key(clear_saved=True)
    return JSONResponse({'ok': True, 'message': '입력 및 저장된 API 키를 삭제했습니다.', 'ai': status})

def _normalize_gemini_model_id(value: Any) -> str:
    model_id = str(value or '').strip()
    if model_id.startswith('models/'):
        model_id = model_id.split('/', 1)[1]
    return clean_text(model_id, 100)

def _gemini_model_score(item: dict[str, Any]) -> tuple[Any, ...]:
    model_id = _normalize_gemini_model_id(item.get('id')).lower()
    display = str(item.get('display_name') or '').lower()
    combined = f'{model_id} {display}'
    excluded = ('embedding', 'aqa', 'imagen', 'veo', 'tts', 'live', 'audio', 'image', 'robotics', 'computer-use')
    unsuitable = any(token in combined for token in excluded)
    is_gemini = 'gemini' in combined
    is_flash = 'flash' in combined
    is_lite = 'lite' in combined
    is_preview = any(token in combined for token in ('preview', 'experimental', '-exp', 'latest'))
    numbers = tuple(int(value) for value in re.findall(r'\d+', model_id)[:3])
    padded_numbers = numbers + (0,) * (3 - len(numbers))
    return (
        0 if unsuitable else 1,
        1 if is_gemini else 0,
        1 if is_flash else 0,
        0 if is_lite else 1,
        0 if is_preview else 1,
        *padded_numbers,
        model_id,
    )

def _is_review_compatible_gemini_model(item: dict[str, Any]) -> bool:
    model_id = _normalize_gemini_model_id(item.get('id')).lower()
    display = str(item.get('display_name') or '').lower()
    combined = f'{model_id} {display}'
    excluded = ('embedding', 'aqa', 'imagen', 'veo', 'tts', 'live', 'audio', 'image', 'robotics', 'computer-use')
    return 'gemini' in combined and not any(token in combined for token in excluded)

def _select_gemini_model(models: list[dict[str, Any]], current: str = '') -> str:
    current_id = _normalize_gemini_model_id(current)
    model_ids = {_normalize_gemini_model_id(item.get('id')) for item in models}
    if current_id and current_id in model_ids:
        return current_id
    if not models:
        return current_id or DEFAULT_GEMINI_MODEL
    return _normalize_gemini_model_id(max(models, key=_gemini_model_score).get('id'))

def call_gemini_model_list(api_key: str | None = None) -> dict[str, Any]:
    key = str(api_key or runtime_settings.api_key() or '').strip()
    if not key:
        return {'ok': False, 'message': 'Gemini API 키를 먼저 입력하세요.', 'models': []}
    models: list[dict[str, Any]] = []
    page_token = ''
    try:
        while True:
            query = {'key': key, 'pageSize': '1000'}
            if page_token:
                query['pageToken'] = page_token
            url = 'https://generativelanguage.googleapis.com/v1beta/models?' + urllib.parse.urlencode(query)
            request = urllib.request.Request(url, headers={'Accept': 'application/json'}, method='GET')
            response, tls_attempt = open_verified_url(request, timeout=25)
            with response:
                raw = response.read().decode('utf-8', errors='replace')
            runtime_settings.set_ai_tls_status(tls_attempt.mode, tls_attempt.label, '')
            payload = json.loads(raw)
            for row in payload.get('models', []):
                methods = [str(value) for value in row.get('supportedGenerationMethods', [])]
                if 'generateContent' not in methods:
                    continue
                model_id = _normalize_gemini_model_id(row.get('baseModelId') or row.get('name'))
                if not model_id:
                    continue
                models.append({
                    'id': model_id,
                    'display_name': clean_text(row.get('displayName') or model_id, 128),
                    'description': clean_text(row.get('description') or '', 400),
                    'version': clean_text(row.get('version') or '', 40),
                    'input_token_limit': int(row.get('inputTokenLimit') or 0),
                    'output_token_limit': int(row.get('outputTokenLimit') or 0),
                })
            page_token = str(payload.get('nextPageToken') or '').strip()
            if not page_token:
                break
        unique = {item['id']: item for item in models if _is_review_compatible_gemini_model(item)}
        models = sorted(unique.values(), key=_gemini_model_score, reverse=True)
        if not models:
            return {'ok': False, 'message': '이 API 키에서 ReMap 문제 검토에 사용할 수 있는 Gemini 텍스트 모델을 찾지 못했습니다.', 'models': []}
        runtime_settings.update_available_models(models)
        selected = _select_gemini_model(models, runtime_settings.model())
        return {
            'ok': True,
            'message': f'사용 가능한 텍스트 생성 모델 {len(models)}개를 확인했습니다. · 연결 방식: {tls_attempt.label}',
            'models': models,
            'tls_mode': tls_attempt.mode,
            'tls_label': tls_attempt.label,
            'selected': selected,
            'current_available': runtime_settings.model() in {item['id'] for item in models},
        }
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode('utf-8', errors='replace')[:500]
        runtime_settings.set_ai_tls_status('', '', f'HTTP {exc.code}')
        return {'ok': False, 'message': friendly_gemini_error(int(exc.code), detail), 'models': []}
    except GeminiCertificateError as exc:
        runtime_settings.set_ai_tls_status('certificate_failed', '인증서 검증 실패', str(exc))
        return {'ok': False, 'message': f'Gemini 모델 목록 조회 실패: {clean_text(exc, 360)}', 'models': [], 'error_kind': 'certificate'}
    except Exception as exc:
        runtime_settings.set_ai_tls_status('', '', clean_text(exc, 240))
        return {'ok': False, 'message': f'Gemini 모델 목록 조회 실패: {clean_text(exc, 240)}', 'models': []}

def call_gemini_connection_test() -> dict[str, Any]:
    api_key = runtime_settings.api_key()
    if not api_key:
        return {'ok': False, 'message': 'Gemini API 키를 먼저 입력하세요.'}
    model_result = call_gemini_model_list(api_key)
    if not model_result.get('ok'):
        return model_result
    selected = str(model_result.get('selected') or '').strip()
    previous = runtime_settings.model()
    if selected and selected != previous:
        runtime_settings.set_model(selected)
    model = runtime_settings.model() or DEFAULT_GEMINI_MODEL
    body = {
        'contents': [{'parts': [{'text': 'Reply with exactly: REMAP_OK'}]}],
        'generationConfig': {'temperature': 0, 'maxOutputTokens': 16},
    }
    data = json.dumps(body).encode('utf-8')
    url = f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}'
    request = urllib.request.Request(url, data=data, headers={'Content-Type': 'application/json'}, method='POST')
    try:
        response, tls_attempt = open_verified_url(request, timeout=25)
        with response:
            raw = response.read().decode('utf-8', errors='replace')
        runtime_settings.set_ai_tls_status(tls_attempt.mode, tls_attempt.label, '')
        parsed = json.loads(raw)
        response_text = parsed.get('candidates', [{}])[0].get('content', {}).get('parts', [{}])[0].get('text', '')
        changed = bool(selected and selected != previous)
        message = f'Gemini 연결 성공 · 연결 방식: {tls_attempt.label}'
        if changed:
            message += f' · 사용 가능한 모델로 자동 변경: {model}'
        return {
            'ok': True,
            'message': message,
            'model': model,
            'tls_mode': tls_attempt.mode,
            'tls_label': tls_attempt.label,
            'response': clean_text(response_text, 80),
            'models': model_result.get('models', []),
            'auto_selected': changed,
        }
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode('utf-8', errors='replace')[:500]
        runtime_settings.set_ai_tls_status('', '', f'HTTP {exc.code}')
        return {'ok': False, 'message': friendly_gemini_error(int(exc.code), detail), 'model': model, 'models': model_result.get('models', [])}
    except GeminiCertificateError as exc:
        runtime_settings.set_ai_tls_status('certificate_failed', '인증서 검증 실패', str(exc))
        return {'ok': False, 'message': f'Gemini 연결 실패: {clean_text(exc, 360)}', 'model': model, 'models': model_result.get('models', []), 'error_kind': 'certificate'}
    except Exception as exc:
        runtime_settings.set_ai_tls_status('', '', clean_text(exc, 240))
        return {'ok': False, 'message': f'Gemini 연결 실패: {clean_text(exc, 240)}', 'model': model, 'models': model_result.get('models', [])}

@app.post('/api/system/ai_models')
async def list_ai_models(request: Request, payload: dict[str, Any] | None = None) -> JSONResponse:
    values = payload or {}
    supplied_key = clean_text(values.get('api_key'), 500)
    if supplied_key and runtime_settings.mode in {'developer', 'windows'} and not local_settings_allowed(_request_client_host(request)):
        return JSONResponse({'ok': False, 'message': 'API 키를 사용한 모델 조회는 서버 PC의 로컬 교사 화면에서만 허용됩니다.'}, status_code=403)
    result = await asyncio.to_thread(call_gemini_model_list, supplied_key or None)
    if result.get('ok') and result.get('selected'):
        try:
            status = runtime_settings.set_model(str(result['selected']))
            result['ai'] = status
        except ValueError:
            pass
    return JSONResponse(result, status_code=200 if result.get('ok') else 400)

@app.post('/api/system/ai_test')
async def test_ai_settings(request: Request) -> JSONResponse:
    # Testing consumes a tiny API request, so on local builds only the server PC
    # may trigger it. Render keeps the existing environment-managed behavior.
    if runtime_settings.mode in {'developer', 'windows'} and not local_settings_allowed(_request_client_host(request)):
        return JSONResponse({'ok': False, 'message': 'AI 연결 테스트는 서버 PC의 로컬 교사 화면에서만 실행할 수 있습니다.'}, status_code=403)
    result = await asyncio.to_thread(call_gemini_connection_test)
    return JSONResponse(result, status_code=200 if result.get('ok') else 400)

@app.get('/api/system/student_shortcut')
async def student_shortcut(request: Request, room: str = '') -> Response:
    room_code = normalize_room_code(room)
    base_url = get_network_base_url(request)
    target_url = f'{base_url}/?code={room_code}' if room_code else f'{base_url}/'

    # Windows local builds can create a real Shell Link whose visible file icon
    # is the ReMap representative character. Render and non-Windows developer
    # environments keep the portable Internet Shortcut fallback.
    if os.name == 'nt' and runtime_settings.mode in {'windows', 'developer'}:
        try:
            icon_source = STATIC_DIR / 'remap.ico'
            stable_icon = runtime_settings.data_dir / 'ReMap_Student.ico'
            stable_icon.parent.mkdir(parents=True, exist_ok=True)
            stable_icon.write_bytes(icon_source.read_bytes())
            link_path = runtime_settings.shortcuts_dir / 'ReMap 수업 시작.lnk'
            await asyncio.to_thread(create_windows_shell_link, link_path, target_url, stable_icon)
            filename = 'ReMap 수업 시작.lnk'
            return Response(
                content=link_path.read_bytes(),
                media_type='application/x-ms-shortcut',
                headers={
                    'Content-Disposition': f"attachment; filename=ReMap_Student.lnk; filename*=UTF-8''{quote(filename)}",
                    'Cache-Control': 'no-store',
                },
            )
        except Exception:
            pass

    content = build_windows_internet_shortcut(target_url)
    filename = 'ReMap 수업 시작.url'
    return Response(
        content=content,
        media_type='application/internet-shortcut',
        headers={
            'Content-Disposition': f"attachment; filename=ReMap_Student.url; filename*=UTF-8''{quote(filename)}",
            'Cache-Control': 'no-store',
        },
    )

@app.get('/api/system/qr.png')
async def room_qr_png(request: Request, room: str = '') -> Response:
    room_code = normalize_room_code(room)
    base_url = get_network_base_url(request)
    target_url = f'{base_url}/?code={room_code}' if room_code else f'{base_url}/'
    try:
        import qrcode
    except Exception:
        return JSONResponse({'ok': False, 'message': 'QR 라이브러리를 불러오지 못했습니다.'}, status_code=500)
    image = qrcode.make(target_url)
    buffer = BytesIO()
    image.save(buffer, format='PNG')
    filename = f'ReMap_QR_{room_code or "접속"}.png'
    return Response(
        buffer.getvalue(),
        media_type='image/png',
        headers={
            'Content-Disposition': f"attachment; filename=ReMap_QR.png; filename*=UTF-8''{quote(filename)}",
            'Cache-Control': 'no-store',
        },
    )

@app.post('/api/system/open_data_folder')
async def open_data_folder(request: Request) -> JSONResponse:
    if not local_settings_allowed(_request_client_host(request)):
        return JSONResponse({'ok': False, 'message': '이 기능은 서버 PC의 로컬 교사 화면에서만 사용할 수 있습니다.'}, status_code=403)
    target = runtime_settings.data_dir
    try:
        if os.name == 'nt':
            os.startfile(str(target))  # type: ignore[attr-defined]
        elif sys.platform == 'darwin':
            subprocess.Popen(['open', str(target)])
        else:
            subprocess.Popen(['xdg-open', str(target)])
    except Exception as exc:
        return JSONResponse({'ok': False, 'message': f'폴더를 열지 못했습니다: {clean_text(exc, 160)}'}, status_code=500)
    return JSONResponse({'ok': True, 'message': 'ReMap 저장 폴더를 열었습니다.'})

@app.get('/api/room/qr.svg')
async def room_qr_svg(request: Request, code: str = '') -> Response:
    room_code = normalize_room_code(code)
    base_url = get_network_base_url(request)
    target_url = f'{base_url}/?code={room_code}' if room_code else f'{base_url}/'
    try:
        import qrcode
        import qrcode.image.svg
    except Exception:
        fallback = (
            '<svg xmlns="http://www.w3.org/2000/svg" width="240" height="240" viewBox="0 0 240 240">'
            '<rect width="240" height="240" rx="18" fill="#ffffff"/>'
            '<text x="120" y="108" text-anchor="middle" font-family="Arial" font-size="16" fill="#111827">QR 라이브러리 필요</text>'
            '<text x="120" y="134" text-anchor="middle" font-family="Arial" font-size="13" fill="#475569">pip install -r requirements.txt</text>'
            '</svg>'
        )
        return Response(fallback, media_type='image/svg+xml')
    img = qrcode.make(
        target_url,
        image_factory=qrcode.image.svg.SvgPathImage,
        box_size=8,
        border=3,
    )
    buffer = BytesIO()
    img.save(buffer)
    return Response(buffer.getvalue(), media_type='image/svg+xml', headers={'Cache-Control': 'no-store'})

@app.get('/character/{color_value}.svg')
async def character_svg(color_value: str) -> Response:
    return Response(content=build_character_svg(color_value), media_type='image/svg+xml')

@app.get('/')
async def index() -> HTMLResponse:
    return HTMLResponse(STUDENT_HTML)

@app.get('/teacher')
async def teacher_page() -> HTMLResponse:
    return HTMLResponse(TEACHER_HTML)

@app.get('/teacher/ceremony')
async def teacher_ceremony_page(room: str = '') -> HTMLResponse:
    token = bind_room(room) if room else None
    try:
        stored = state.get('final_results')
        payload = stored if isinstance(stored, dict) else build_game_end_payload()
        payload_json = json.dumps(payload, ensure_ascii=False)
        html = TEACHER_CEREMONY_HTML.replace('__PAYLOAD__', payload_json)
        return HTMLResponse(
            html,
            headers={
                'Cache-Control': 'no-store, no-cache, must-revalidate, max-age=0',
                'Pragma': 'no-cache',
                'Expires': '0',
            },
        )
    finally:
        unbind_room(token)

@app.get('/api/room/info')
async def room_info(code: str) -> JSONResponse:
    room_code = normalize_room_code(code)
    token = bind_room(room_code)
    if token is None:
        return JSONResponse({'ok': False, 'title': '', 'game_mode': 'solo', 'team_count': 0, 'question_count': 0, 'question_time_limit': 0, 'map_width': 0, 'map_height': 0, 'map_type': 'open', 'map_label': '', 'status': 'invalid'})
    try:
        valid = bool(state['settings']['room_code']) and room_code == state['settings']['room_code']
        return JSONResponse({'ok': valid, 'title': state['settings']['room_title'] if valid else '', 'teacher_owner': state['settings'].get('teacher_owner', '') if valid else '', 'game_mode': state['settings'].get('game_mode', 'solo') if valid else 'solo', 'team_count': state['settings']['team_count'] if valid and state['settings'].get('game_mode') == 'team' else 0, 'question_count': state['settings']['question_count'] if valid else 0, 'question_time_limit': state['settings']['question_time_limit'] if valid else 0, 'map_width': state['settings']['map_width'] if valid else 0, 'map_height': state['settings']['map_height'] if valid else 0, 'map_type': state['settings'].get('map_type', 'open') if valid else 'open', 'map_label': map_label() if valid else '', 'treasure_enabled': bool(state['settings'].get('treasure_enabled')) if valid else False, 'round_id': int(state.get('round_id') or 1) if valid else 0, 'status': state['game_status'] if valid else 'invalid'})
    finally:
        unbind_room(token)

@app.post('/api/room/prepare')
async def room_prepare(payload: dict[str, Any]) -> JSONResponse:
    code = normalize_room_code(payload.get('code'))
    token = bind_room(code)
    if token is None:
        return JSONResponse({'ok': False, 'message': '존재하지 않는 방 코드입니다.'}, status_code=400)
    try:
        nickname = clean_text(payload.get('nickname'), MAX_NICKNAME_LEN)
        if not state['settings']['room_code'] or code != state['settings']['room_code']:
            return JSONResponse({'ok': False, 'message': '존재하지 않는 방 코드입니다.'}, status_code=400)
        if state['game_status'] in ('running', 'countdown'):
            return JSONResponse({'ok': False, 'message': '이미 시작된 방입니다.'}, status_code=400)
        if not nickname:
            return JSONResponse({'ok': False, 'message': '닉네임을 입력하세요.'}, status_code=400)
        cleanup_local_presence_records()
        duplicate_player = next((p for p in state['players'].values() if p.nickname.lower() == nickname.lower()), None)
        if duplicate_player:
            if duplicate_player.ws is not None:
                return JSONResponse({'ok': False, 'message': '이미 사용 중인 닉네임입니다.'}, status_code=400)
            # 복구 고유번호가 없는 다른 브라우저/기기는 새 참가자로 취급합니다.
            # 준비 화면에서는 이전 비접속 기록을 제거해 같은 닉네임이 중복되지 않게 합니다.
            remove_player_record(duplicate_player.id, '새 접속으로 교체')
        duplicate_pending = next((p for p in state['pending_participants'].values() if pending_is_active(p) and p.nickname.lower() == nickname.lower()), None)
        if duplicate_pending:
            return JSONResponse({'ok': False, 'message': '이미 문제를 입력 중인 닉네임입니다.'}, status_code=400)
        pending_id = str(uuid.uuid4())
        state['pending_participants'][pending_id] = PendingParticipant(id=pending_id, nickname=nickname)
        await broadcast_state()
        return JSONResponse({'ok': True, 'pending_id': pending_id, 'title': state['settings']['room_title'], 'game_mode': state['settings'].get('game_mode', 'solo'), 'team_count': state['settings']['team_count'] if state['settings'].get('game_mode') == 'team' else 0, 'question_count': state['settings']['question_count'], 'question_time_limit': state['settings']['question_time_limit'], 'map_width': state['settings']['map_width'], 'map_height': state['settings']['map_height'], 'map_type': state['settings'].get('map_type', 'open'), 'map_label': map_label(), 'treasure_enabled': bool(state['settings'].get('treasure_enabled')), 'round_id': int(state.get('round_id') or 1), 'status': state['game_status']})
    finally:
        unbind_room(token)

@app.post('/api/room/presence')
async def room_presence(payload: dict[str, Any]) -> JSONResponse:
    room_code = normalize_room_code(payload.get('code'))
    pending_id = str(payload.get('pending_id') or '').strip()
    token = bind_room(room_code)
    if token is None:
        return JSONResponse({'ok': False, 'active': False}, status_code=404)
    try:
        pending = state['pending_participants'].get(pending_id)
        if not pending:
            return JSONResponse({'ok': True, 'active': False})
        pending.last_seen_at = time.time()
        return JSONResponse({'ok': True, 'active': True})
    finally:
        unbind_room(token)

@app.post('/api/room/cancel_prepare_beacon')
async def room_cancel_prepare_beacon(code: str = '', pending_id: str = '') -> JSONResponse:
    room_code = normalize_room_code(code)
    token = bind_room(room_code)
    if token is None:
        return JSONResponse({'ok': True})
    try:
        if pending_id:
            state['pending_participants'].pop(str(pending_id).strip(), None)
        await broadcast_state()
        return JSONResponse({'ok': True})
    finally:
        unbind_room(token)

@app.post('/api/room/cancel_prepare')
async def room_cancel_prepare(payload: dict[str, Any]) -> JSONResponse:
    pending_id = str(payload.get('pending_id') or '').strip()
    room_code = normalize_room_code(payload.get('code'))
    candidate_codes = [room_code] if room_code else list(rooms.keys())
    for code in candidate_codes:
        token = bind_room(code)
        if token is None:
            continue
        try:
            if pending_id and pending_id in state['pending_participants']:
                state['pending_participants'].pop(pending_id, None)
                await broadcast_state()
                break
        finally:
            unbind_room(token)
    return JSONResponse({'ok': True})

@app.get('/api/state')
async def get_state(room: str = '') -> JSONResponse:
    room_code = normalize_room_code(room)
    token = bind_room(room_code) if room_code else None
    try:
        return JSONResponse(full_payload())
    finally:
        unbind_room(token)

@app.post('/api/teacher/create_room')
async def create_room(payload: dict[str, Any]) -> JSONResponse:
    # Multiple teachers can use the same server. Every teacher-created room gets
    # its own state bucket keyed by the room code, so rooms do not interfere.
    room_code = new_room_code()
    token = bind_room(room_code, create=True)
    if token is None:
        return JSONResponse({'ok': False, 'message': '방 코드를 생성하지 못했습니다.'}, status_code=500)
    reset_runtime(keep_room=False)
    room_title = clean_text(payload.get('room_title'), MAX_ROOM_TITLE_LEN) or DEFAULTS['room_title']
    teacher_owner = clean_text(payload.get('teacher_owner'), MAX_NICKNAME_LEN)
    map_type = str(payload.get('map_type') or DEFAULTS['map_type']).strip()
    if map_type not in {'open', 'maze'}:
        map_type = DEFAULTS['map_type']
    treasure_enabled = bool(payload.get('treasure_enabled'))
    raw_treasure_questions = payload.get('treasure_questions') if isinstance(payload.get('treasure_questions'), list) else []
    treasure_count = clamp_int(payload.get('treasure_count'), 1, 1, 12)
    treasure_questions = normalize_treasure_questions(raw_treasure_questions) if treasure_enabled else []
    if treasure_enabled and len(treasure_questions) != treasure_count:
        unbind_room(token)
        rooms.pop(room_code, None)
        return JSONResponse({'ok': False, 'message': f'보물상자 문제 ON 상태에서는 보물 문제 {treasure_count}개를 모두 완성해야 합니다.'}, status_code=400)
    background_data_url = payload.get('background_data_url')
    if isinstance(background_data_url, str) and background_data_url.startswith('data:image/'):
        background_data_url = background_data_url[:MAX_BACKGROUND_DATA_URL_LEN]
    else:
        background_data_url = None
    state['settings']['room_title'] = room_title
    state['settings']['teacher_owner'] = teacher_owner
    state['settings']['room_code'] = room_code
    state['settings']['game_mode'] = 'team' if str(payload.get('game_mode') or 'solo') == 'team' else 'solo'
    state['settings']['team_count'] = clamp_int(payload.get('team_count'), DEFAULTS['team_count'], 2, 5) if state['settings']['game_mode'] == 'team' else 0
    state['settings']['map_type'] = map_type
    state['settings']['treasure_enabled'] = treasure_enabled
    state['treasure_questions'] = treasure_questions
    state['settings']['map_width'] = clamp_int(payload.get('map_width'), DEFAULTS['map_width'], 480, 2400)
    state['settings']['map_height'] = clamp_int(payload.get('map_height'), DEFAULTS['map_height'], 360, 1600)
    state['settings']['question_count'] = clamp_int(payload.get('question_count'), DEFAULTS['question_count'], 1, 20)
    state['settings']['question_time_limit'] = clamp_int(payload.get('question_time_limit'), DEFAULTS['question_time_limit'], 5, 180)
    state['settings']['total_game_time'] = clamp_int(payload.get('total_game_time'), DEFAULTS['total_game_time'], 30, 3600)
    state['settings']['score_win'] = clamp_int(payload.get('score_win'), DEFAULTS['score_win'], -20, 100)
    state['settings']['score_draw'] = clamp_int(payload.get('score_draw'), DEFAULTS['score_draw'], -20, 100)
    state['settings']['score_lose'] = clamp_int(payload.get('score_lose'), DEFAULTS['score_lose'], -20, 100)
    state['settings']['player_speed'] = clamp_float(payload.get('player_speed'), DEFAULTS['player_speed'], 1.0, 20.0)
    state['settings']['background_data_url'] = background_data_url
    generate_treasure_chests()
    state['game_status'] = 'lobby'
    log(f"방 생성: {state['settings']['room_title']} ({state['settings']['room_code']})")
    await broadcast_state()
    response = JSONResponse({'ok': True, 'room_code': state['settings']['room_code'], 'settings': state['settings']})
    unbind_room(token)
    return response

@app.post('/api/teacher/start')
async def start_game(room: str = '') -> JSONResponse:
    token = bind_room(room)
    if token is None:
        return JSONResponse({'ok': False, 'message': '관리할 방을 찾을 수 없습니다.'}, status_code=404)
    if not state['settings']['room_code']:
        unbind_room(token)
        return JSONResponse({'ok': False, 'message': '먼저 방을 생성하세요.'}, status_code=400)
    # Starting a new round invalidates the previous ceremony snapshot.  Scores
    # and participants are intentionally left untouched so teachers can either
    # continue the same room or use "다음 게임 준비" for a full reset.
    state['final_results'] = None
    state['game_status'] = 'countdown'
    state['game_started_at'] = None
    state['game_end_at'] = None
    # v3.41: do not regenerate treasure positions at game start.
    # Teachers and students can already see the lobby map before starting;
    # the chests should stay at those visible positions when the game begins.
    if state['settings'].get('treasure_enabled') and state.get('treasure_questions') and not state.get('treasure_chests'):
        generate_treasure_chests()
    state['countdown_end_at'] = time.time() + 4
    log('게임 시작 카운트다운')
    await broadcast_state()
    unbind_room(token)
    return JSONResponse({'ok': True})

@app.post('/api/teacher/end')
async def teacher_end_game(room: str = '') -> JSONResponse:
    token = bind_room(room)
    if token is None:
        return JSONResponse({'ok': False, 'message': '관리할 방을 찾을 수 없습니다.'}, status_code=404)
    try:
        await end_game('teacher')
        return JSONResponse({'ok': True})
    finally:
        unbind_room(token)

@app.post('/api/teacher/new_room_setup')
async def teacher_new_room_setup(room: str = '') -> JSONResponse:
    token = bind_room(room)
    if token is None:
        return JSONResponse({'ok': True})
    # [새 방 설정]은 기존 방을 닫고 학생 화면을 코드 입력 첫 화면으로 돌려보낸다.
    # 게임이 아직 시작되지 않은 lobby 상태에서는 /api/teacher/end가 동작하지 않으므로
    # 별도의 방 닫기 흐름으로 참가자/대기자를 모두 정리한다.
    for p in list(state['players'].values()):
        if p.ws:
            await safe_send(p.ws, {'type': 'reset', 'target': 'home', 'message': '선생님이 새 방 설정을 시작했습니다. 방 코드를 다시 입력하세요.'})
            try:
                await p.ws.close()
            except Exception:
                pass
    reset_runtime(keep_room=False)
    log('새 방 설정을 위해 기존 방을 닫았습니다.')
    await broadcast_state()
    unbind_room(token)
    return JSONResponse({'ok': True})

@app.post('/api/teacher/clear_background')
async def clear_background(room: str = '') -> JSONResponse:
    token = bind_room(room)
    if token is None:
        return JSONResponse({'ok': False, 'message': '관리할 방을 찾을 수 없습니다.'}, status_code=404)
    state['settings']['background_data_url'] = None
    log('기본 배경 복원')
    await broadcast_state()
    unbind_room(token)
    return JSONResponse({'ok': True})

@app.post('/api/teacher/reset')
async def teacher_reset_game(room: str = '') -> JSONResponse:
    token = bind_room(room)
    if token is None:
        return JSONResponse({'ok': False, 'message': '관리할 방을 찾을 수 없습니다.'}, status_code=404)
    try:
        cleanup_local_presence_records()
        # 다음 게임에는 현재 실제로 연결된 학생만 이어갑니다. 이미 연결이 끊긴
        # 학생은 이전 게임의 최종 스냅샷에는 남지만 새 게임 참가자에는 포함하지 않습니다.
        for player_id, player in list(state['players'].items()):
            if player.ws is None:
                remove_player_record(player_id, '다음 게임 준비에서 제외')

        state['round_id'] = max(1, int(state.get('round_id') or 1)) + 1
        next_round_id = int(state['round_id'])
        now = time.time()
        state['pending_participants'].clear()
        state['encounters'].clear()
        state['battles'].clear()
        state['game_status'] = 'lobby'
        state['game_started_at'] = None
        state['game_end_at'] = None
        state['countdown_end_at'] = None
        state['team_scores'] = {t: 0 for t in TEAM_ORDER}
        state['last_player_position_broadcast_at'] = 0.0
        state['last_teacher_position_broadcast_at'] = 0.0
        state['pending_player_position_ids'] = set()
        state['pending_teacher_position_ids'] = set()
        state['state_revision'] = int(state.get('state_revision') or 0) + 1
        state['ai_reviews'] = {}
        state['ai_review_meta'] = {}
        state['final_results'] = None
        state['logs'] = []

        if state['settings'].get('treasure_enabled') and state.get('treasure_questions'):
            generate_treasure_chests()
        else:
            state['treasure_chests'] = []

        retained_players = connected_players()
        # 모든 기존 위치를 맵 밖으로 잠시 이동한 뒤 새 위치를 뽑으면 서로의
        # 이전 좌표 때문에 불필요하게 배치가 제한되지 않습니다.
        for player in retained_players:
            player.x = -9999
            player.y = -9999
        for player in retained_players:
            player.x, player.y = random_spawn()
            player.direction = 'right'
            player.score = 0
            player.state = 'moving'
            player.battles_played = 0
            player.correct_count = 0
            player.answer_count = 0
            player.treasure_score = 0
            player.treasure_correct_count = 0
            player.treasure_answer_count = 0
            player.questions = []
            player.treasure_solved.clear()
            player.treasure_results.clear()
            player.current_treasure_id = ''
            player.round_id = next_round_id
            player.reconnect_token = str(uuid.uuid4())
            player.last_move_at = now
            player.last_seen_at = now
            player.disconnected_at = None

        log(f'다음 게임 준비 완료 · 기존 참가자 {len(retained_players)}명 유지')
        for player in retained_players:
            if not player.ws:
                continue
            await safe_send(player.ws, {
                'type': 'next_round',
                'message': '다음 게임 준비가 완료되었습니다. 새 문제를 입력하세요.',
                'player_id': player.id,
                'reconnect_token': player.reconnect_token,
                'round_id': next_round_id,
                'submitted': False,
                'player': get_public_player(player),
                'settings': state['settings'],
                'room_title': state['settings']['room_title'],
                'room_code': state['settings']['room_code'],
                'room': room_payload(),
            })
        await broadcast_state()
        return JSONResponse({'ok': True, 'retained_count': len(retained_players), 'round_id': next_round_id})
    finally:
        unbind_room(token)

AI_REVIEW_STATUSES = {'통과', '확인 필요', '오류 가능성', '표현 모호', '검토 불가'}
MAX_AI_REVIEW_QUESTIONS = 80

def collect_question_review_items() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    players = sorted(state['players'].values(), key=lambda p: (p.team if p.team else 'Z', p.nickname.lower()))
    for player in players:
        for idx, q in enumerate(player.questions, start=1):
            answer_text = q.choices[q.answer] if 0 <= q.answer < len(q.choices) else ''
            items.append({
                'key': f'{player.id}:{idx}',
                'player_id': player.id,
                'nickname': player.nickname,
                'team': player.team,
                'question_no': idx,
                'question': q.text,
                'choices': list(q.choices),
                'selected_answer_number': int(q.answer) + 1,
                'selected_answer': answer_text,
            })
    return items

def answer_candidate_numbers(text: Any) -> set[int]:
    raw = str(text or '')
    found: set[int] = set()
    circled = {'①': 1, '②': 2, '③': 3, '④': 4, '➀': 1, '➁': 2, '➂': 3, '➃': 4}
    for ch, num in circled.items():
        if ch in raw:
            found.add(num)
    for m in re.finditer(r'(?<!\d)([1-4])\s*(?:번|[.)]|$)', raw):
        found.add(int(m.group(1)))
    return found

def needs_external_fact_check(question: Any) -> bool:
    q = str(question or '')
    external_terms = [
        '위치', '지역구', '주소', '소재', '소재지', '어디', '현재', '최근', '올해', '작년', '내년',
        '학교', '기관', '회사', '업체', '교장', '교감', '대통령', '총리', '시장', '교육감',
        '날짜', '시간', '가격', '요금', '전화', '홈페이지', '인구', '순위', '랭킹'
    ]
    return any(term in q for term in external_terms)

def sanitize_ai_review_item(raw: dict[str, Any], item_by_key: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    key = str(raw.get('key') or '').strip()
    base = item_by_key.get(key)
    if not base:
        return None
    status = str(raw.get('status') or '검토 불가').strip()
    if status not in AI_REVIEW_STATUSES:
        status = '검토 불가'
    summary = clean_text(raw.get('summary'), 220) or 'AI 검토 의견 없음'
    suggested_answer = clean_text(raw.get('suggested_answer'), 120)
    confidence = str(raw.get('confidence') or '').strip()
    if confidence not in {'높음', '보통', '낮음'}:
        confidence = '보통'

    # 보수적 후처리: AI가 여러 선택지를 동시에 정답처럼 제시하면 최종 판정하지 않는다.
    candidates = answer_candidate_numbers(suggested_answer)
    if len(candidates) >= 2:
        status = '표현 모호'
        confidence = '낮음'
        summary = 'AI가 여러 선택지를 정답 후보로 판단했습니다. 문제 표현 또는 선택지 구성을 교사가 확인해야 합니다.'
        suggested_answer = '교사 확인 필요'

    # 외부 사실 확인형 문항은 AI가 맞다/틀리다를 단정하지 않도록 낮춘다.
    # 예: 학교 위치, 지역구, 최신 정보, 기관/인물/날짜/가격 등
    if needs_external_fact_check(base.get('question')) and status in {'통과', '오류 가능성'}:
        status = '확인 필요'
        confidence = '낮음'
        summary = '학교 위치, 지역구, 주소, 현재 정보처럼 외부 사실 확인이 필요한 문항입니다. AI 단독 판단보다 교사 확인이 필요합니다.'
        suggested_answer = '교사 확인 필요'

    return {
        **base,
        'status': status,
        'summary': summary,
        'suggested_answer': suggested_answer,
        'confidence': confidence,
    }

def parse_json_from_text(text: str) -> dict[str, Any]:
    text = str(text or '').strip()
    if not text:
        raise ValueError('empty response')
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    match = re.search(r'```(?:json)?\s*(\{[\s\S]*?\})\s*```', text, re.IGNORECASE)
    if match:
        return json.loads(match.group(1))
    first = text.find('{')
    last = text.rfind('}')
    if first >= 0 and last > first:
        return json.loads(text[first:last+1])
    raise ValueError('json not found')

def make_external_fact_review(base: dict[str, Any]) -> dict[str, Any]:
    return {
        **base,
        'status': '확인 필요',
        'summary': '위치, 주소, 지역구, 학교/기관 정보, 최신 정보처럼 외부 사실 확인이 필요한 문항입니다. AI가 검색 없이 단정하지 않고 교사 확인이 필요합니다.',
        'suggested_answer': '교사 확인 필요',
        'confidence': '낮음',
    }

def make_ai_unavailable_review(base: dict[str, Any], message: str) -> dict[str, Any]:
    return {
        **base,
        'status': '검토 불가',
        'summary': clean_text(message, 220) or 'AI 검토를 일시적으로 사용할 수 없습니다. 게임 진행에는 영향이 없습니다.',
        'suggested_answer': '교사 확인 필요',
        'confidence': '낮음',
    }

def friendly_gemini_error(code: int | None = None, detail: str = '') -> str:
    detail_text = str(detail or '')
    if code == 503:
        return 'Gemini API 서버가 일시적으로 혼잡합니다. 잠시 후 다시 AI 문제 검토를 눌러주세요. 학생 입장, 게임 진행, 배틀 기능에는 영향이 없습니다.'
    if code == 429:
        return 'Gemini 무료 API 요청 한도 또는 사용량 제한에 도달했을 수 있습니다. 잠시 후 다시 시도하거나 나중에 검토해주세요.'
    if code in {401, 403}:
        return 'Gemini API 키 또는 권한을 확인해야 합니다. 교사 화면의 AI 설정 또는 서버 환경변수를 확인해주세요.'
    if code == 404:
        return '선택한 Gemini 모델을 사용할 수 없습니다. 모델 목록을 새로 불러오면 사용 가능한 모델이 자동으로 선택됩니다.'
    if code in {500, 502, 504}:
        return 'Gemini API가 일시적으로 응답하지 않습니다. 잠시 후 다시 시도해주세요.'
    if detail_text:
        compact = re.sub(r'\s+', ' ', detail_text).strip()[:180]
        return f'AI 검토 API 오류가 발생했습니다. 잠시 후 다시 시도해주세요. ({compact})'
    return 'AI 검토 API 오류가 발생했습니다. 잠시 후 다시 시도해주세요.'

def gemini_model_candidates() -> list[str]:
    primary = runtime_settings.model()
    cached = runtime_settings.available_models()
    if not cached and runtime_settings.api_key():
        result = call_gemini_model_list(runtime_settings.api_key())
        cached = result.get('models', []) if result.get('ok') else []
    selected = _select_gemini_model(cached, primary) if cached else primary
    if selected and selected != primary:
        runtime_settings.set_model(selected)
    values = [selected] + [str(item.get('id') or '') for item in cached[:4]]
    seen: set[str] = set()
    out: list[str] = []
    for value in values:
        clean = _normalize_gemini_model_id(value)
        if clean and clean not in seen:
            seen.add(clean)
            out.append(clean)
    return out

def call_gemini_review(items: list[dict[str, Any]]) -> dict[str, Any]:
    api_key = runtime_settings.api_key()
    if not api_key:
        return {
            'ok': False,
            'error_kind': 'missing_key',
            'message': 'Gemini API 키가 설정되어 있지 않습니다. 교사 화면의 [AI 설정]에서 키를 입력하거나 Render 환경변수 GEMINI_API_KEY를 설정해주세요.',
            'items': [],
        }

    payload_items = []
    for item in items[:MAX_AI_REVIEW_QUESTIONS]:
        payload_items.append({
            'key': item['key'],
            'question': item['question'],
            'choices': item['choices'],
            'selected_answer_number': item['selected_answer_number'],
            'selected_answer': item['selected_answer'],
        })

    prompt_instructions = """너는 교사용 참고 의견을 제공하는 보조 검토자다. 최종 정답 판정자가 아니다.
학생 개인정보를 추론하지 말고, 제공된 문제와 선택지만 보고 매우 보수적으로 판단한다.
학생이 고른 정답이 명확히 맞아 보일 때만 "통과"로 분류한다.
학생이 고른 정답이 명확히 틀렸다고 확신할 때만 "오류 가능성"으로 분류한다.
조금이라도 확실하지 않으면 "확인 필요" 또는 "검토 불가"로 분류한다.
정답 후보는 최대 1개만 제시한다. 여러 선택지가 모두 맞을 수 있거나 둘 이상을 정답 후보로 보게 되면 "표현 모호"로 분류한다.
학교 위치, 지역구, 주소, 현재 정보, 기관 정보, 인물, 날짜, 가격처럼 외부 사실 확인이나 최신 정보가 필요한 문항은 추측하지 말고 "검토 불가" 또는 "확인 필요"로 분류한다.
AI의 내부 지식만으로 맞다/틀리다를 단정하지 않는다.
출력은 반드시 JSON 객체 하나만 사용한다. 설명 문장은 JSON 밖에 쓰지 않는다.

상태값은 다음 중 하나만 사용한다: 통과, 확인 필요, 오류 가능성, 표현 모호, 검토 불가.
confidence는 다음 중 하나만 사용한다: 높음, 보통, 낮음. 확신이 없으면 반드시 낮음으로 둔다.
summary는 교사가 참고할 수 있게 한 문장으로 짧게 쓴다. 최종 판정이 아니라 참고 의견임을 전제로 쓴다.
JSON 형식:
{"items":[{"key":"문제키","status":"통과|확인 필요|오류 가능성|표현 모호|검토 불가","summary":"짧은 검토 의견","suggested_answer":"추천 정답 1개 또는 교사 확인 필요 또는 빈 문자열","confidence":"높음|보통|낮음"}]}
"""
    prompt = prompt_instructions + "\n검토할 문제 목록:\n" + json.dumps(payload_items, ensure_ascii=False)

    body = {
        'contents': [{'parts': [{'text': prompt}]}],
        'generationConfig': {'temperature': 0.05, 'response_mime_type': 'application/json'},
    }
    data = json.dumps(body, ensure_ascii=False).encode('utf-8')

    retry_codes = {429, 500, 502, 503, 504}
    last_message = 'AI 검토 API 오류가 발생했습니다. 잠시 후 다시 시도해주세요.'
    last_code: int | None = None
    used_models: list[str] = []

    model_candidates = gemini_model_candidates()
    if not model_candidates:
        discovery = call_gemini_model_list(api_key)
        return {
            'ok': False,
            'error_kind': 'model_discovery_failed',
            'message': discovery.get('message', '사용 가능한 Gemini 모델을 확인하지 못했습니다.'),
            'items': [],
            'used_models': [],
        }

    for model in model_candidates:
        used_models.append(model)
        url = f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}'
        for attempt in range(3):
            req = urllib.request.Request(url, data=data, headers={'Content-Type': 'application/json'}, method='POST')
            try:
                resp, tls_attempt = open_verified_url(req, timeout=70)
                with resp:
                    raw = resp.read().decode('utf-8', errors='replace')
                runtime_settings.set_ai_tls_status(tls_attempt.mode, tls_attempt.label, '')
                parsed = json.loads(raw)
                text = parsed.get('candidates', [{}])[0].get('content', {}).get('parts', [{}])[0].get('text', '')
                result = parse_json_from_text(text)
                return {
                    'ok': True,
                    'message': 'AI 문제 검토 완료',
                    'items': result.get('items', []) if isinstance(result, dict) else [],
                    'model': model,
                    'used_models': used_models,
                    'tls_mode': tls_attempt.mode,
                    'tls_label': tls_attempt.label,
                }
            except urllib.error.HTTPError as e:
                detail = e.read().decode('utf-8', errors='replace')[:700]
                last_code = int(e.code)
                last_message = friendly_gemini_error(last_code, detail)
                if last_code in retry_codes and attempt < 2:
                    time.sleep(1.2 * (attempt + 1))
                    continue
                break
            except GeminiCertificateError as e:
                runtime_settings.set_ai_tls_status('certificate_failed', '인증서 검증 실패', str(e))
                last_message = f'AI 검토 연결 오류: {clean_text(e, 360)}'
                break
            except Exception as e:
                runtime_settings.set_ai_tls_status('', '', clean_text(e, 240))
                last_message = f'AI 검토 연결 오류: {clean_text(e, 240)}'
                if attempt < 1:
                    time.sleep(1.0)
                    continue
                break

    return {
        'ok': False,
        'error_kind': 'api_unavailable',
        'http_status': last_code,
        'message': last_message,
        'items': [],
        'used_models': used_models,
    }

@app.post('/api/teacher/ai_review')
async def teacher_ai_review(room: str = '') -> JSONResponse:
    token = bind_room(room)
    if token is None:
        return JSONResponse({'ok': False, 'message': '관리할 방을 찾을 수 없습니다.', 'items': []}, status_code=404)
    try:
        items = collect_question_review_items()
        if not items:
            return JSONResponse({'ok': False, 'message': '아직 제출된 학생 문제가 없습니다.', 'items': []}, status_code=400)
        if len(items) > MAX_AI_REVIEW_QUESTIONS:
            items = items[:MAX_AI_REVIEW_QUESTIONS]

        reviews: dict[str, dict[str, Any]] = {}
        ai_items: list[dict[str, Any]] = []
        warnings: list[str] = []
        used_model = runtime_settings.model()

        # 검색 없이 판단하기 위험한 최신/외부 사실형 문항은 API에 보내기 전에 교사 확인으로 분류한다.
        # 이렇게 해야 AI가 위치, 주소, 지역구 같은 사실을 그럴듯하게 추측해 오답을 정답처럼 제시하는 일을 줄일 수 있다.
        for item in items:
            if needs_external_fact_check(item.get('question')):
                reviews[item['key']] = make_external_fact_review(item)
            else:
                ai_items.append(item)

        if ai_items:
            item_by_key = {item['key']: item for item in ai_items}
            api_result = await asyncio.to_thread(call_gemini_review, ai_items)
            if api_result.get('ok'):
                used_model = str(api_result.get('model') or used_model)
                for raw in api_result.get('items') or []:
                    if isinstance(raw, dict):
                        cleaned = sanitize_ai_review_item(raw, item_by_key)
                        if cleaned:
                            reviews[cleaned['key']] = cleaned
                # AI가 누락한 문제는 검토 불가로 채워 엑셀/화면에서 빠지지 않도록 한다.
                for key, base in item_by_key.items():
                    if key not in reviews:
                        reviews[key] = make_ai_unavailable_review(base, 'AI 응답에서 이 문제가 누락되었습니다. 교사가 확인해주세요.')
            else:
                message = str(api_result.get('message') or 'AI 검토를 일시적으로 사용할 수 없습니다.')
                warnings.append(message)
                for item in ai_items:
                    reviews[item['key']] = make_ai_unavailable_review(item, message)

        if any(needs_external_fact_check(item.get('question')) for item in items):
            warnings.append('위치·주소·지역구·최신 정보처럼 외부 사실 확인이 필요한 문항은 AI가 단정하지 않고 교사 확인 필요로 표시했습니다.')

        state['ai_reviews'] = reviews
        state['ai_review_meta'] = {
            'reviewed_at': time.strftime('%H:%M:%S'),
            'count': len(reviews),
            'model': used_model,
            'warning': ' / '.join(dict.fromkeys(warnings)) if warnings else '',
        }
        if warnings:
            log(f"AI 문제 검토 완료(일부 확인 필요): {len(reviews)}문항", 'system')
        else:
            log(f"AI 문제 검토 완료: {len(reviews)}문항", 'system')
        await broadcast_state()
        return JSONResponse({'ok': True, 'message': 'AI 문제 검토 완료', 'items': list(reviews.values()), 'meta': state['ai_review_meta']})
    finally:
        unbind_room(token)

def build_questions_workbook_bytes() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = '문제정답정리'

    title = state['settings'].get('room_title') or 'REMAP 방제목'
    mode = '팀전' if state['settings'].get('game_mode') == 'team' else '개인전'

    ws.merge_cells('A1:L1')
    ws['A1'] = f"{title} - 학생 문제/정답 정리"
    ws['A2'] = '게임 모드'
    ws['B2'] = mode
    ws['D2'] = '방 코드'
    ws['E2'] = state['settings'].get('room_code') or '-'
    ws['G2'] = '배틀 문제 수'
    ws['H2'] = state['settings'].get('question_count') or 0

    headers = ['닉네임', '팀', '문제 번호', '문제', '선지 1', '선지 2', '선지 3', '선지 4', '정답', 'AI 검토', 'AI 의견', 'AI 추천답']
    header_row = 4
    for col, value in enumerate(headers, start=1):
        cell = ws.cell(row=header_row, column=col, value=value)
        cell.font = Font(bold=True, color='FFFFFF')
        cell.fill = PatternFill('solid', fgColor='2563EB')
        cell.alignment = Alignment(horizontal='center', vertical='center')

    thin = Side(style='thin', color='D9E5FF')
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    players = sorted(
        state['players'].values(),
        key=lambda p: (p.team if p.team else 'Z', p.nickname.lower())
    )
    row = header_row + 1
    for player in players:
        team_label = f"{player.team}팀" if player.team else '-'
        for idx, q in enumerate(player.questions, start=1):
            review = state.get('ai_reviews', {}).get(f'{player.id}:{idx}', {})
            values = [
                player.nickname,
                team_label,
                idx,
                q.text,
                q.choices[0] if len(q.choices) > 0 else '',
                q.choices[1] if len(q.choices) > 1 else '',
                q.choices[2] if len(q.choices) > 2 else '',
                q.choices[3] if len(q.choices) > 3 else '',
                q.choices[q.answer] if 0 <= q.answer < len(q.choices) else '',
                review.get('status', ''),
                review.get('summary', ''),
                review.get('suggested_answer', ''),
            ]
            for col, value in enumerate(values, start=1):
                cell = ws.cell(row=row, column=col, value=value)
                cell.border = border
                cell.alignment = Alignment(vertical='top', wrap_text=True, horizontal='center' if col in (2,3,10) else 'left')
            row += 1

    if row == header_row + 1:
        ws.cell(row=row, column=1, value='아직 제출된 문제가 없습니다.')
        ws.cell(row=row, column=1).font = Font(italic=True, color='5D7AA6')

    ws['A1'].font = Font(size=15, bold=True, color='173B7A')
    ws['A1'].alignment = Alignment(horizontal='center')

    widths = {'A': 14, 'B': 10, 'C': 10, 'D': 38, 'E': 22, 'F': 22, 'G': 22, 'H': 22, 'I': 22, 'J': 14, 'K': 44, 'L': 22}
    for col, width in widths.items():
        ws.column_dimensions[col].width = width
    ws.freeze_panes = 'A5'

    result_ws = wb.create_sheet('게임결과')
    result_ws.merge_cells('A1:L1')
    result_ws['A1'] = f"{title} - 게임 결과"
    result_ws['A1'].font = Font(size=15, bold=True, color='173B7A')
    result_ws['A1'].alignment = Alignment(horizontal='center')
    result_ws['A2'] = '게임 모드'
    result_ws['B2'] = mode
    result_ws['D2'] = '방 코드'
    result_ws['E2'] = state['settings'].get('room_code') or '-'
    result_ws['G2'] = '상태'
    result_ws['H2'] = '종료' if state.get('game_status') == 'finished' else '진행/대기'

    result_headers = ['순위', '닉네임', '팀', '총점', '배틀 점수', '보물 점수', '배틀 정답', '배틀 응답', '배틀 횟수', '보물 정답', '보물 풀이', '접속 상태']
    for col, value in enumerate(result_headers, start=1):
        cell = result_ws.cell(row=4, column=col, value=value)
        cell.font = Font(bold=True, color='FFFFFF')
        cell.fill = PatternFill('solid', fgColor='0F766E')
        cell.alignment = Alignment(horizontal='center', vertical='center')

    frozen_results = state.get('final_results') if state.get('game_status') == 'finished' else None
    if isinstance(frozen_results, dict) and isinstance(frozen_results.get('rankings'), list):
        result_rows = [dict(item) for item in frozen_results.get('rankings', [])]
    else:
        result_rows = rankings()
    current_players = state.get('players', {})
    for row_index, item in enumerate(result_rows, start=5):
        player = current_players.get(item.get('player_id')) if isinstance(current_players, dict) else None
        total_score = int(item.get('score') or 0)
        treasure_score = int(item.get('treasure_score') or 0)
        values = [
            int(item.get('rank') or (row_index - 4)),
            item.get('nickname') or '',
            (f"{item.get('team')}팀" if item.get('team') else '-'),
            total_score,
            total_score - treasure_score,
            treasure_score,
            int(item.get('correct_count') or 0),
            int(item.get('answer_count') or 0),
            int(item.get('battles_played') or 0),
            int(item.get('treasure_correct_count') or 0),
            int(item.get('treasure_answer_count') or 0),
            ('접속' if player and getattr(player, 'ws', None) else '종료/미접속'),
        ]
        for col, value in enumerate(values, start=1):
            cell = result_ws.cell(row=row_index, column=col, value=value)
            cell.border = border
            cell.alignment = Alignment(horizontal='center', vertical='center')

    if not result_rows:
        result_ws['A5'] = '아직 게임 결과가 없습니다.'
        result_ws['A5'].font = Font(italic=True, color='5D7AA6')

    result_ws.column_dimensions['A'].width = 9
    result_ws.column_dimensions['B'].width = 18
    result_ws.column_dimensions['C'].width = 10
    for col in 'DEFGHIJKL':
        result_ws.column_dimensions[col].width = 13
    result_ws.freeze_panes = 'A5'

    team_rows = team_rankings()
    if team_rows:
        start_row = max(8, 6 + len(result_rows))
        result_ws.cell(row=start_row, column=1, value='팀 순위').font = Font(bold=True, color='173B7A')
        for offset, team_row in enumerate(team_rows, start=1):
            result_ws.cell(row=start_row + offset, column=1, value=team_row.get('rank'))
            result_ws.cell(row=start_row + offset, column=2, value=f"{team_row.get('team')}팀")
            result_ws.cell(row=start_row + offset, column=3, value=team_row.get('score'))

    log_ws = wb.create_sheet('배틀로그')
    log_ws.append(['시간', '종류', '내용'])
    for cell in log_ws[1]:
        cell.font = Font(bold=True, color='FFFFFF')
        cell.fill = PatternFill('solid', fgColor='7C3AED')
        cell.alignment = Alignment(horizontal='center')
    for item in state.get('logs', []):
        log_ws.append([item.get('time', ''), item.get('kind', ''), item.get('message', '')])
    log_ws.column_dimensions['A'].width = 12
    log_ws.column_dimensions['B'].width = 14
    log_ws.column_dimensions['C'].width = 62
    for row_cells in log_ws.iter_rows(min_row=2):
        for cell in row_cells:
            cell.border = border
            cell.alignment = Alignment(vertical='top', wrap_text=True)
    log_ws.freeze_panes = 'A2'

    bio = BytesIO()
    wb.save(bio)
    bio.seek(0)
    return bio.getvalue()

@app.get('/api/teacher/export_questions.xlsx')
async def export_questions_xlsx(room: str = '') -> StreamingResponse:
    token = bind_room(room)
    if token is None:
        token = None
    room_code = state['settings'].get('room_code') or 'room'
    filename = f"remap_questions_results_{room_code}.xlsx"
    payload = build_questions_workbook_bytes()
    if runtime_settings.mode in {'developer', 'windows'}:
        timestamp = time.strftime('%Y%m%d_%H%M%S')
        try:
            (runtime_settings.questions_dir / f"{timestamp}_{filename}").write_bytes(payload)
        except OSError:
            pass
    headers = {'Content-Disposition': f'attachment; filename="{filename}"'}
    response = StreamingResponse(
        BytesIO(payload),
        media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers=headers,
    )
    unbind_room(token)
    return response

def parse_player_questions_payload(questions_raw: Any) -> tuple[list[Question], str | None]:
    if not isinstance(questions_raw, list):
        questions_raw = []
    questions: list[Question] = []
    for q_index, item in enumerate(questions_raw, start=1):
        if not isinstance(item, dict):
            continue
        question_text = clean_text(item.get('text'), MAX_QUESTION_TEXT_LEN)
        raw_choices = item.get('choices') or []
        if not isinstance(raw_choices, list):
            raw_choices = []
        choices = [clean_text(value, MAX_CHOICE_TEXT_LEN) for value in raw_choices[:4]]
        blocked = find_blocked_profanity(question_text) or next(
            (term for choice in choices for term in [find_blocked_profanity(choice)] if term),
            None,
        )
        if blocked:
            return [], f'{q_index}번 문제 또는 선택지에 사용할 수 없는 표현이 포함되어 있습니다. 다시 작성해주세요.'
        answer = clamp_int(item.get('answer'), 0, 0, 3)
        if question_text and len(choices) == 4 and all(choices) and 0 <= answer < 4:
            questions.append(Question(text=question_text, choices=choices, answer=answer))
    required_count = int(state['settings']['question_count'])
    if len(questions) != required_count:
        return [], f'이 방은 문제 {required_count}개를 정확히 입력해야 합니다.'
    return questions, None

def player_session_payload(message_type: str, player: Player) -> dict[str, Any]:
    return {
        'type': message_type,
        'player_id': player.id,
        'reconnect_token': player.reconnect_token,
        'round_id': int(state.get('round_id') or 1),
        'submitted': player_has_submitted(player),
        'player': get_public_player(player),
        'settings': state['settings'],
        'room_title': state['settings']['room_title'],
        'room_code': state['settings']['room_code'],
        'room': room_payload(),
    }

@app.websocket('/ws/player')
@app.websocket('//ws/player')
async def ws_player(ws: WebSocket) -> None:
    await ws.accept()
    player_id: str | None = None
    room_token = None
    try:
        while True:
            msg = await ws.receive_json()
            msg_type = msg.get('type')
            if player_id:
                current_player = state['players'].get(player_id)
                if current_player and current_player.ws is ws:
                    current_player.last_seen_at = time.time()

            if msg_type == 'join':
                room_code = normalize_room_code(msg.get('room_code'))
                if room_token is None:
                    room_token = bind_room(room_code)
                if room_token is None or not state['settings']['room_code'] or room_code != state['settings']['room_code']:
                    await safe_send(ws, {'type': 'error', 'message': '방이 종료되었거나 새 방으로 변경되었습니다. 나가기를 누른 뒤 다시 입장해주세요.'})
                    continue
                if state['game_status'] in ('running', 'countdown'):
                    await safe_send(ws, {'type': 'error', 'message': '이미 시작된 방입니다.'})
                    continue
                pending_id = str(msg.get('pending_id') or '').strip()
                pending = state['pending_participants'].pop(pending_id, None) if pending_id else None
                nickname = clean_text(pending.nickname if pending else msg.get('nickname'), MAX_NICKNAME_LEN)
                raw_team = str(msg.get('team') or '').strip().upper()
                team = raw_team if state['settings'].get('game_mode') == 'team' else ''
                if state['settings'].get('game_mode') == 'team':
                    color = TEAM_COLORS.get(team, TEAM_COLORS['A'])
                else:
                    raw_color = str(msg.get('color') or CHAR_COLORS[0])
                    color = raw_color if raw_color in CHAR_COLORS else CHAR_COLORS[0]
                if not nickname:
                    await safe_send(ws, {'type': 'error', 'message': '닉네임을 입력하세요.'})
                    continue
                if state['settings'].get('game_mode') == 'team' and team not in allowed_teams():
                    await safe_send(ws, {'type': 'error', 'message': '선택할 수 없는 팀입니다.'})
                    continue
                questions, question_error = parse_player_questions_payload(msg.get('questions') or [])
                if question_error:
                    await safe_send(ws, {'type': 'error', 'message': question_error})
                    continue

                # 더블클릭/재전송은 같은 참가자를 두 번 만들지 않습니다.
                if player_id and player_id in state['players']:
                    existing = state['players'][player_id]
                    await safe_send(ws, player_session_payload('joined', existing))
                    continue
                duplicate = next((p for p in state['players'].values() if p.nickname.lower() == nickname.lower()), None)
                if duplicate:
                    if duplicate.ws is not None:
                        await safe_send(ws, {'type': 'error', 'message': '이미 입장한 닉네임입니다. 기존 화면을 사용하거나 나가기 후 다시 입장해주세요.'})
                        continue
                    # 닉네임만 같다고 기존 정보를 넘겨주지 않습니다. 고유번호와
                    # 재접속 토큰이 없는 접속은 새 참가자로 처리합니다.
                    remove_player_record(duplicate.id, '새 참가자로 교체')

                x, y = random_spawn()
                player_id = str(uuid.uuid4())
                reconnect_token = str(uuid.uuid4())
                now = time.time()
                player = Player(
                    id=player_id,
                    nickname=nickname,
                    team=team,
                    color=color,
                    x=x,
                    y=y,
                    ws=ws,
                    questions=questions,
                    last_move_at=now,
                    reconnect_token=reconnect_token,
                    round_id=int(state.get('round_id') or 1),
                    last_seen_at=now,
                )
                state['players'][player_id] = player
                team_log = f'({team})' if team else ''
                log(f'{nickname}{team_log} 입장')
                await safe_send(ws, player_session_payload('joined', player))
                await broadcast_state()

            elif msg_type == 'resume':
                room_code = normalize_room_code(msg.get('room_code'))
                if room_token is None:
                    room_token = bind_room(room_code)
                if room_token is None or room_code != state['settings'].get('room_code'):
                    await safe_send(ws, {'type': 'error', 'message': '방 코드가 달라 이전 접속을 복구하지 못했습니다.'})
                    continue
                resume_id = str(msg.get('player_id') or '')
                resume_token = str(msg.get('reconnect_token') or '')
                resume_round = clamp_int(msg.get('round_id'), 0, 0, 1_000_000_000)
                p = state['players'].get(resume_id)
                current_round = int(state.get('round_id') or 1)
                if (
                    not p
                    or not p.reconnect_token
                    or p.reconnect_token != resume_token
                    or resume_round != current_round
                    or int(getattr(p, 'round_id', 0) or 0) != current_round
                ):
                    await safe_send(ws, {'type': 'error', 'message': '이전 접속의 방 또는 게임 번호가 달라 복구하지 못했습니다. 새로 입장해주세요.'})
                    continue
                previous_ws = p.ws
                player_id = p.id
                p.ws = ws
                p.disconnected_at = None
                p.last_move_at = time.time()
                p.last_seen_at = time.time()
                if previous_ws and previous_ws is not ws:
                    try:
                        await previous_ws.close(code=1000, reason='reconnected from same participant')
                    except Exception:
                        pass
                await safe_send(ws, player_session_payload('resumed', p))
                log(f'{p.nickname} 재접속')
                await broadcast_state()

            elif msg_type == 'submit_round' and player_id:
                p = state['players'].get(player_id)
                if not p or p.ws is not ws:
                    await safe_send(ws, {'type': 'error', 'message': '참가자 정보를 찾지 못했습니다. 다시 입장해주세요.'})
                    continue
                if state['game_status'] != 'lobby':
                    await safe_send(ws, {'type': 'error', 'message': '현재는 새 문제를 제출할 수 없습니다.'})
                    continue
                submitted_round = clamp_int(msg.get('round_id'), 0, 0, 1_000_000_000)
                if submitted_round != int(state.get('round_id') or 1) or int(p.round_id) != submitted_round:
                    await safe_send(ws, {'type': 'error', 'message': '게임 번호가 변경되었습니다. 화면을 새로고침한 뒤 다시 시도해주세요.'})
                    continue
                raw_team = str(msg.get('team') or p.team or '').strip().upper()
                if state['settings'].get('game_mode') == 'team':
                    if raw_team not in allowed_teams():
                        await safe_send(ws, {'type': 'error', 'message': '선택할 수 없는 팀입니다.'})
                        continue
                    p.team = raw_team
                    p.color = TEAM_COLORS.get(raw_team, TEAM_COLORS['A'])
                else:
                    raw_color = str(msg.get('color') or p.color or CHAR_COLORS[0])
                    p.team = ''
                    p.color = raw_color if raw_color in CHAR_COLORS else p.color
                questions, question_error = parse_player_questions_payload(msg.get('questions') or [])
                if question_error:
                    await safe_send(ws, {'type': 'error', 'message': question_error})
                    continue
                p.questions = questions
                p.last_seen_at = time.time()
                p.last_move_at = time.time()
                log(f'{p.nickname} 다음 게임 문제 제출 완료')
                await safe_send(ws, player_session_payload('joined', p))
                await broadcast_state()

            elif msg_type == 'heartbeat' and player_id:
                p = state['players'].get(player_id)
                if p and p.ws is ws:
                    p.last_seen_at = time.time()
                    await safe_send(ws, {'type': 'heartbeat_ack', 'round_id': int(state.get('round_id') or 1)})

            elif msg_type == 'move' and player_id:
                p = state['players'].get(player_id)
                if not p or p.state == 'battling' or state['game_status'] == 'finished' or not player_has_submitted(p):
                    continue
                dx = clamp_float(msg.get('dx'), 0.0, -1.0, 1.0)
                dy = clamp_float(msg.get('dy'), 0.0, -1.0, 1.0)
                mag = math.hypot(dx, dy)
                if mag > 1:
                    dx /= mag
                    dy /= mag
                if abs(dx) >= abs(dy) and dx > 0:
                    p.direction = 'right'
                elif abs(dx) >= abs(dy) and dx < 0:
                    p.direction = 'left'
                elif dy > 0:
                    p.direction = 'down'
                elif dy < 0:
                    p.direction = 'up'
                now = time.time()
                last_move_at = float(getattr(p, 'last_move_at', 0.0) or 0.0)
                elapsed = (now - last_move_at) if last_move_at else (1 / 60)
                if elapsed < 0:
                    elapsed = 0
                elapsed = min(elapsed, 1 / 15)
                p.last_move_at = now
                speed = clamp_float(state['settings'].get('player_speed'), DEFAULTS['player_speed'], 1.0, 20.0)
                distance = speed * 60 * elapsed
                map_width = clamp_int(state['settings'].get('map_width'), DEFAULTS['map_width'], 480, 2400)
                map_height = clamp_int(state['settings'].get('map_height'), DEFAULTS['map_height'], 360, 1600)
                next_x = max(16, min(map_width - 16, p.x + dx * distance))
                next_y = max(16, min(map_height - 16, p.y + dy * distance))
                if not collides_with_walls(next_x, p.y):
                    p.x = next_x
                if not collides_with_walls(p.x, next_y):
                    p.y = next_y
                await try_collisions_for(p)
                if p.state == 'moving':
                    await try_treasure_for(p)
                await broadcast_positions(p.id, now)

            elif msg_type == 'treasure_answer' and player_id:
                p = state['players'].get(player_id)
                chest_id = str(msg.get('chest_id') or '')
                if not p or not chest_id or p.current_treasure_id != chest_id:
                    continue
                selected = clamp_int(msg.get('selected'), -1, -1, 3)
                if selected < 0:
                    continue
                time_used = clamp_float(msg.get('time_used'), 0.0, 0.0, float(state['settings'].get('question_time_limit') or DEFAULTS['question_time_limit']))
                await finish_treasure_question(p, chest_id, selected, timed_out=False, time_used=time_used)

            elif msg_type == 'answer' and player_id:
                battle_id = msg.get('battle_id')
                selected = clamp_int(msg.get('selected'), -1, -1, 3)
                time_used = clamp_float(msg.get('time_used'), 0.0, 0.0, float(state['settings'].get('question_time_limit') or DEFAULTS['question_time_limit']))
                battle = state['battles'].get(battle_id)
                if not battle or battle.status != 'active':
                    continue
                side = battle.side_a if battle.side_a.player_id == player_id else battle.side_b
                if side.finished or side.current_index >= len(side.questions):
                    continue
                q = side.questions[side.current_index]
                if selected < 0:
                    continue
                correct = selected == q.answer
                side.answers.append({'selected': selected, 'correct': correct, 'time_used': time_used})
                player = state['players'].get(player_id)
                if player:
                    player.answer_count += 1
                    if correct:
                        player.correct_count += 1
                side.current_index += 1
                await send_to_player(player_id, {'type': 'battle_feedback', 'correct': correct, 'selected': selected, 'timed_out': False})
                await send_battle_question(battle, player_id)
                await broadcast_state()

            elif msg_type == 'leave' and player_id:
                removed = remove_player_record(player_id, '퇴장')
                if removed:
                    await broadcast_state()
                player_id = None
                try:
                    await ws.close()
                except Exception:
                    pass
                break
    except (WebSocketDisconnect, OSError, RuntimeError, ConnectionError):
        # 모바일 회전, 화면 잠금, 네트워크 전환으로 인한 종료는 정상적인
        # 일시 연결 끊김으로 다룹니다. 고유번호/토큰이 같으면 65초 안에 복구됩니다.
        pass
    finally:
        if player_id and player_id in state['players']:
            if await mark_player_disconnected(player_id, ws, '연결 일시 끊김 - 재접속 대기'):
                await broadcast_state()
        release_ws_resources(ws)
        unbind_room(room_token)

@app.websocket('/ws/teacher')
@app.websocket('//ws/teacher')
async def ws_teacher(ws: WebSocket) -> None:
    room_code = normalize_room_code(ws.query_params.get('room'))
    room_token = bind_room(room_code) if room_code else None
    await ws.accept()
    state['teacher_clients'].add(ws)
    try:
        await safe_send(ws, full_payload())
        while True:
            await ws.receive_text()
    except (WebSocketDisconnect, OSError, RuntimeError, ConnectionError):
        pass
    finally:
        state['teacher_clients'].discard(ws)
        release_ws_resources(ws)
        unbind_room(room_token)

TEACHER_CEREMONY_HTML = """
<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>ReMap 시상식</title>
<style>
__REMAP_CSS__
</style>
</head>
<body>
__RM_SPRITE__
__RM_WORLD__
<div class="topbar">
  <div class="brand"><svg class="ic" aria-hidden="true"><use href="#ic-remap"/></svg>ReMap</div>
  <div class="title">REMAP</div>
  <button class="close" onclick="window.close()"><svg class="ic" aria-hidden="true"><use href="#ic-x"/></svg>닫기</button>
</div>
<main class="wrap">
  <section class="head">
    <div class="kicker"><svg class="ic" aria-hidden="true"><use href="#ic-trophy"/></svg>FINAL CEREMONY</div>
    <h1 class="rmInk sun">최종 결과 시상식</h1>
    <div class="sub">오늘의 ReMap 결과를 학생들과 함께 확인하세요.</div>
    <div id="scoreRule" class="scoreRule"></div>
  </section>
  <div id="banner" class="banner"></div>
  <section class="grid">
    <div class="panel">
      <h2><svg class="ic" aria-hidden="true"><use href="#ic-trophy"/></svg>개인 시상대</h2>
      <div id="podium" class="podium"></div>
      <h2 style="margin-top:20px"><svg class="ic" aria-hidden="true"><use href="#ic-list"/></svg>전체 개인 순위</h2>
      <div id="fullRank" class="list"></div>
    </div>
    <div class="panel">
      <h2><svg class="ic" aria-hidden="true"><use href="#ic-star"/></svg>MVP</h2>
      <div id="mvp" class="mvp"></div>
      <h2 style="margin-top:20px"><svg class="ic" aria-hidden="true"><use href="#ic-flag"/></svg>팀 순위</h2>
      <div id="teamRank" class="list"></div>
      <h2 style="margin-top:20px"><svg class="ic" aria-hidden="true"><use href="#ic-swords"/></svg>배틀 로그</h2>
      <div id="logs" class="log"></div>
    </div>
  </section>
  <div class="foot"><button class="home" onclick="window.close()"><svg class="ic" aria-hidden="true"><use href="#ic-home"/></svg>닫기</button></div>
</main>
<script>
const payload=__PAYLOAD__;
function escapeHtml(v){return String(v??'').replace(/[&<>"']/g,m=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));}
function charUrl(c){return '/character/'+encodeURIComponent(String(c||'#3f8fe0').replace('#',''))+'.svg';}
function ic(n){return '<svg class="ic" aria-hidden="true"><use href="#ic-'+n+'"/></svg>';}
function medal(r){return r===1?ic('trophy'):r<=3?ic('medal'):ic('star');}
function wdl(p){
  const w=Number(p.wins||0),d=Number(p.draws||0),l=Number(p.losses||0);
  return `<span class="wdl" title="승 ${w} · 무 ${d} · 패 ${l}"><b class="w">${w}승</b><b class="d">${d}무</b><b class="l">${l}패</b></span>`;
}
const ranks=payload.rankings||[], stats=payload.player_stats||[], teams=payload.team_rankings||[], logs=payload.logs||[];
const rule=payload.score_rule||{win:3,draw:1,lose:0};
document.getElementById('scoreRule').innerHTML=
  `<span>점수 규칙</span><b class="win">승리 ${Number(rule.win)}점</b><span>·</span><b class="draw">무승부 ${Number(rule.draw)}점</b><span>·</span><b class="lose">패배 ${Number(rule.lose)}점</b>`+
  `<span>→ 최종 점수 = 승리 수 × ${Number(rule.win)} + 무승부 수 × ${Number(rule.draw)}</span>`;

const byRank={};ranks.slice(0,3).forEach(r=>byRank[Number(r.rank)||0]=r);
document.getElementById('banner').innerHTML=payload.winner_team
  ? `<div class="bannerIcon">${ic('trophy')}</div><div><span class="mini">팀전 우승</span><strong>${escapeHtml(payload.winner_team.team)}팀</strong><span>${Number(payload.winner_team.score||0)}점으로 우승!</span></div>`
  : `<div class="bannerIcon">${ic('flag')}</div><div><span class="mini">게임 모드</span><strong>개인전 결과</strong><span>개인 순위와 MVP를 확인합니다.</span></div>`;

function podiumSlot(p,rank){
  if(!p) return `<div class="podiumItem rank${rank}"><div class="meta">기록 없음</div><span class="name">참가자 없음</span><div class="score">-</div><div class="base">${rank}</div></div>`;
  const confetti=rank===1?'<div class="confetti"><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i></div>':'';
  const crown=rank===1?`<div class="winnerCrown" aria-hidden="true">${ic('crown')}</div>`:'';
  return `<div class="podiumItem rank${rank}">
    <div class="spotlight" aria-hidden="true"></div>${confetti}${crown}
    <img class="avatar" src="${charUrl(p.color)}" alt="">
    <span class="rankBadge">${medal(rank)}${rank}위</span>
    <span class="name">${escapeHtml(p.nickname)}</span>
    <div class="meta">${p.team?escapeHtml(p.team)+'팀 · ':''}정답 ${Number(p.correct_count||0)}개 · 배틀 ${Number(p.battles_played||0)}회</div>
    ${wdl(p)}
    <div class="score">${Number(p.score||0)}점</div>
    <div class="base">${rank}</div>
  </div>`;
}
document.getElementById('podium').innerHTML=ranks.length?[2,1,3].map(r=>podiumSlot(byRank[r],r)).join(''):'<div class="empty">아직 결과가 없습니다.</div>';

document.getElementById('fullRank').innerHTML=stats.length?stats.map((p,i)=>
  `<div class="item"><span>${i+1}. ${escapeHtml(p.nickname)}${p.team?` <span class="mini">(${escapeHtml(p.team)})</span>`:''}${wdl(p)}<br><span class="mini">정답 ${Number(p.correct_count||0)}/${Number(p.answer_count||0)} · 배틀 ${Number(p.battles_played||0)}회</span></span><strong>${Number(p.score||0)}점</strong></div>`
).join(''):'<div class="empty">참가자 기록이 없습니다.</div>';

const mvp=ranks[0]||null,best=payload.best_correct||null,most=payload.most_battles||null;
document.getElementById('mvp').innerHTML=
  `<div class="mvpCard"><div class="mvpIcon">${ic('crown')}</div><div><b>${mvp?escapeHtml(mvp.nickname):'-'}</b><div class="mini">최고 점수 MVP · ${mvp?Number(mvp.score||0):0}점</div></div></div>`+
  `<div class="mvpCard"><div class="mvpIcon">${ic('target')}</div><div><b>${best?escapeHtml(best.nickname):'-'}</b><div class="mini">가장 많이 맞힌 학생 · ${best?Number(best.correct_count||0):0}개</div></div></div>`+
  `<div class="mvpCard"><div class="mvpIcon">${ic('swords')}</div><div><b>${most?escapeHtml(most.nickname):'-'}</b><div class="mini">가장 많은 배틀 · ${most?Number(most.battles_played||0):0}회</div></div></div>`;

document.getElementById('teamRank').innerHTML=teams.length?teams.map(t=>
  `<div class="item"><span>${Number(t.rank||0)}. ${escapeHtml(t.team)}팀</span><strong>${Number(t.score||0)}점</strong></div>`).join(''):'<div class="empty">개인전 모드</div>';
document.getElementById('logs').innerHTML=logs.length?logs.slice().reverse().map(l=>
  `<div class="item"><span>${escapeHtml(l.time||'')}</span><span>${escapeHtml(l.message||'')}</span></div>`).join(''):'<div class="empty">배틀 기록 없음</div>';
</script>
</body>
</html>
"""

STUDENT_HTML = """
<!doctype html>
<html lang='ko'>
<head>
<meta charset='utf-8' />
<meta name='viewport' content='width=device-width, initial-scale=1, viewport-fit=cover' />
<title>ReMap 코어</title>
<style>
__REMAP_CSS__
</style>
</head>
<body>
__RM_SPRITE__
__RM_WORLD__
<div class='topbar'>
  <div class='brand'><svg class="ic" aria-hidden="true"><use href="#ic-remap"/></svg>ReMap</div>
  <div id='roomTitleBar' class='roomTitle'>REMAP</div>
  <div class='topActions'>
    <div id='statusBar' class='statusBadge'>[현재상황: 준비 중]</div>
    <button id='topLeaveBtn' class='topLeaveBtn' type='button'><svg class="ic" aria-hidden="true"><use href="#ic-home"/></svg>나가기</button>
  </div>
</div>
<div id='joinScreen'>
  <div class='joinGate'>
    <div class='gateMark'><svg class="ic" aria-hidden="true"><use href="#ic-remap"/></svg></div>
    <h1 class='rmInk'>ReMap</h1>
    <div class='gateSub'><svg class="ic" aria-hidden="true"><use href="#ic-sparkle"/></svg>내가 만든 문제로 친구와 겨루는 교실 게임</div>
  </div>
  <div class='joinMascotStage'>
    <div class='mascotLineup joinMascotLineup' role='img' aria-label='ReMap 캐릭터 5종'><img src='/character/3f8fe0.svg' alt='' style='--i:0'><img src='/character/e8513f.svg' alt='' style='--i:1'><img src='/character/ffd341.svg' alt='' style='--i:2'><img src='/character/2f9e4f.svg' alt='' style='--i:3'><img src='/character/8a6ad0.svg' alt='' style='--i:4'></div>
  </div>
  <div class='card'>
    <div class='joinTicketHead'><svg class="ic" aria-hidden="true"><use href="#ic-signpost"/></svg><h1>방 입장</h1></div>
    <div class='mini'>방 코드와 닉네임을 입력하면 참가 준비 화면으로 들어갑니다.</div>
    <div class='stack'>
      <input id='roomCode' placeholder='방 코드' maxlength='4' autocomplete='off' />
      <input id='nickname' placeholder='닉네임' maxlength='12' autocomplete='off' />
      <button id='checkRoomBtn' class='rmCta'>다음<svg class="ic lg" aria-hidden="true"><use href="#ic-play"/></svg></button>
    </div>
    <div id='roomInfo' class='mini'></div>
    <div class='studyMeta'>
      <div class='studyHeadline'>문제를 만드는 학생, 배움의 주체가 되다</div>
      <div class='studySubtitle'>- 학생 주도형 복습 소프트웨어 ReMap의 개발 및 적용 -</div>
      <div class='studyScope'>연구 적용 대상: 고등학교 1·2학년<br>활용 가능 대상: 초·중·고 전 학년 · 활용 교과: 전 교과</div>
    </div>
  </div>
</div>
<div id='prepScreen'>
  <div class='card'>
    <div class='prepTitleRow'><svg class="ic" aria-hidden="true"><use href="#ic-pencil"/></svg><h1>참가 준비</h1><span class='badge'>문제를 만들면 입장</span></div>
    <div class='mini'>방 정보를 확인하고, 팀과 색을 고른 뒤, 친구에게 낼 문제를 만들어 주세요.</div>
    <div class='row prepLayout'>
      <div class='panel prepInfoPanel'>
        <h3>방 정보</h3>
        <div class='infoGrid studentRoomInfoGrid'>
          <div class='infoCard infoTitleCard'><div class='label'>방 제목</div><div class='value' id='infoTitle'>-</div></div>
          <div class='infoCard compactInfoCard'><div class='label'>방 코드</div><div class='value' id='infoCode'>-</div></div>
          <div class='infoCard compactInfoCard'><div class='label'>게임 모드</div><div class='value' id='infoMode'>-</div></div>
          <div class='infoCard compactInfoCard'><div class='label'>배틀당 문제 수</div><div class='value' id='infoQuestions'>-</div></div>
          <div class='infoCard compactInfoCard'><div class='label'>제한시간</div><div class='value' id='infoTime'>-</div></div>
          <div class='infoCard compactInfoCard'><div class='label'>맵 종류</div><div class='value' id='infoMap'>-</div></div>
          <div class='infoCard compactInfoCard'><div class='label'>닉네임</div><div class='value' id='infoNickname'>-</div></div>
        </div>
        <div id='teamSection'>
          <div class='prepSubLabel'><svg class="ic" aria-hidden="true"><use href="#ic-flag"/></svg>팀 선택</div>
          <div id='teamWrap' class='teamWrap'></div>
        </div>
        <div class='prepSubLabel' style='margin-top:12px'><svg class="ic" aria-hidden="true"><use href="#ic-sparkle"/></svg>내 캐릭터 색</div>
        <div id='colorHelp' class='mini'>개인전에서는 색상을 직접 고를 수 있어요. 팀전에서는 팀 색상으로 고정됩니다.</div>
        <div id='colorWrap' class='colorWrap'></div>
      </div>
      <div class='panel prepQuestionPanel'>
        <div><h3>나만의 문제 만들기</h3><span class='badge' id='requiredCount'>문제 0개 필수</span></div>
        <div class='mini'>여기서 만든 문제를 친구가 풀게 됩니다. 설정된 개수만큼 모두 채워야 입장할 수 있어요.</div>
        <div id='questionsList'></div>
      </div>
    </div>
    <div class='row prepActions'>
      <button id='backBtn' class='ghost'><svg class="ic" aria-hidden="true"><use href="#ic-home"/></svg>나가기</button>
      <button id='joinBtn'><svg class="ic" aria-hidden="true"><use href="#ic-check"/></svg>입장 완료</button>
    </div>
  </div>
</div>
<div id='gameScreen'>
  <aside id='studentLeft' class='studentCol'>
    <div class='panel'><h3>내 정보</h3><div id='topInfo'></div></div>
    <div class='panel'><h3>진행 중인 배틀</h3><div id='battleList'></div></div>
    <div class='leaveWrap'><button id='leaveBtn' class='ghost'><svg class="ic" aria-hidden="true"><use href="#ic-home"/></svg>나가기</button></div>
  </aside>
  <main id='studentCenter' class='studentMain'>
    <div class='panel studentMapPanel'>
      <div class='mapHeader'>
        <div class='mapTitleWrap'>
          <h3><svg class="ic" aria-hidden="true"><use href="#ic-map"/></svg>게임 맵</h3>
          <div class='mini'>방향키 또는 WASD로 움직이고, 친구와 만나면 퀴즈 배틀이 시작됩니다.</div>
        </div>
        <span class='teamPill'><svg class="ic" aria-hidden="true"><use href="#ic-bolt"/></svg>실시간</span>
      </div>
      <div id='mapWrap'>
        <div id='mapZoomControls' class='mapZoomControls' aria-label='맵 크기 조절'>
          <button id='mapZoomOutBtn' type='button'>−</button><span id='mapZoomValue'>100%</span><button id='mapZoomInBtn' type='button'>＋</button>
        </div>
        <canvas id='gameCanvas' width='1060' height='612'></canvas>
      </div>
    </div>
  </main>
  <aside id='studentRight' class='studentCol'>
    <div class='panel'><h3>개인 순위</h3><div id='rankingList'></div></div>
    <div class='panel'><h3>팀 순위</h3><div id='teamRankingList'></div></div>
    <div class='panel'><h3>이벤트 로그</h3><div id='logList'></div></div>
  </aside>
</div>
<div id='touchMovePad' aria-label='모바일 이동 조이스틱'>
  <div class='joyBase'></div>
  <div class='joyHint'></div>
  <div class='joyKnob'></div>
</div>
<div id='battleOverlay'>
  <div id='battleCard'>
    <div class='battleHeader'>
      <div>
        <h2 class='battleTitleText'><svg class="ic" aria-hidden="true"><use href="#ic-swords"/></svg><span id='battleTitle'>배틀 시작</span></h2>
        <div class='mini' id='battleMeta'></div>
      </div>
      <div class='battleTimerPill'><svg class="ic" aria-hidden="true"><use href="#ic-timer"/></svg><span id='battleTimer'>제한시간</span></div>
    </div>
    <div class='battleProgressBar'><span id='battleProgressFill' style='width:0%'></span></div>
    <div class='battleQuestionBox' id='battleQuestion'></div>
    <div id='battleChoices'></div>
  </div>
</div>
<div id='battleEffect'></div>
<div id='resultOverlay'>
  <div class='resultCard' id='resultCard'>
    <div class='resultBurst' aria-hidden='true'><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i></div>
    <h2 id='resultTitle'>배틀 결과</h2>
    <div id='resultText'></div>
    <button id='resultConfirmBtn'>확인</button>
  </div>
</div>
<div id='countdownOverlay'>
  <span class='countRing' aria-hidden='true'></span>
  <span class='countRing' aria-hidden='true'></span>
  <div id='countdownText'>3</div>
</div>
<div id='endTransition' aria-hidden='true'>
  <span class='curtain top'></span>
  <span class='curtain bottom'></span>
  <span class='endStamp'>게임 종료</span>
</div>
<div id='toast' class='bottom'></div>
<div id='endScreen'>
  <div class='card awardShell'>
    <div class='awardHeader'>
      <div class='brandMascotWrap'><img class='brandMascot' id='headerMascotLeft' src='/character/3f8fe0.svg' alt='ReMap 캐릭터'></div>
      <div class='awardTitleBox'>
        <div class='awardKicker'><svg class="ic" aria-hidden="true"><use href="#ic-trophy"/></svg><span>FINAL CEREMONY</span></div>
        <h1 class='awardMainTitle rmInk sun'>최종 결과 시상식</h1>
        <div class='awardSubtitle'>오늘의 배틀 결과를 확인해요</div>
      </div>
      <div class='brandMascotWrap'><img class='brandMascot' id='headerMascotRight' src='/character/3f8fe0.svg' alt='ReMap 캐릭터'></div>
    </div>
    <div class='scoreRuleStrip' id='scoreRuleStrip'></div>
    <div id='finalTeamRanks'></div>
    <div class='awardGrid'>
      <div class='awardCard'><div id='finalRanks'></div></div>
      <div class='awardCard'>
        <div id='finalMvp'></div>
        <h3 class='awardSectionTitle' style='margin-top:14px'><svg class="ic" aria-hidden="true"><use href="#ic-list"/></svg>최근 로그</h3>
        <div id='finalLogs' class='awardLogList'></div>
      </div>
    </div>
    <div class='awardFooter'><button id='endHomeBtn' class='ghost'><svg class="ic" aria-hidden="true"><use href="#ic-home"/></svg>홈으로</button></div>
  </div>
</div>
<script>__RM_WORLD_JS__</script>
<script>
const CHAR_COLORS = __CHAR_COLORS__;
const TEAM_COLORS = {'A':'#3f8fe0','B':'#e8513f','C':'#ffd341','D':'#2f9e4f','E':'#9aa6b4'};
const state={socket:null,playerId:null,reconnectToken:null,roundId:0,myPlayer:null,players:[],rankings:[],teamRankings:[],battles:[],settings:null,gameStatus:'idle',remainingTime:0,logs:[],keys:{},questions:[],currentBattle:null,timerHandle:null,bgImage:null,selectedTeam:'A',selectedColor:CHAR_COLORS[0],roomCode:'',roomTitle:'',nickname:'',autoResultHide:null,roomInfo:null,pendingId:null,mapWalls:[],treasureChests:[],countdownActive:false,countdownTimer:null,renderPlayers:{},lastFrameTs:0,lastMoveSentAt:0,animationFrameId:null,gameLoopRunning:false,intentionalClose:false,reconnectAttempts:0,reconnectTimer:null,heartbeatTimer:null,pendingHeartbeatTimer:null,joining:false,awaitingRoundSubmission:false};
const roomCodeInput=document.getElementById('roomCode'), nicknameInput=document.getElementById('nickname');
const questionsList=document.getElementById('questionsList'), joinBtn=document.getElementById('joinBtn'), checkRoomBtn=document.getElementById('checkRoomBtn');
const joinScreen=document.getElementById('joinScreen'), prepScreen=document.getElementById('prepScreen'), gameScreen=document.getElementById('gameScreen'), endScreen=document.getElementById('endScreen');
const canvas=document.getElementById('gameCanvas'), ctx=canvas.getContext('2d'), topInfo=document.getElementById('topInfo'), rankingList=document.getElementById('rankingList'), teamRankingList=document.getElementById('teamRankingList'), battleList=document.getElementById('battleList'), logList=document.getElementById('logList');
const battleOverlay=document.getElementById('battleOverlay'), battleCard=document.getElementById('battleCard'), battleTitle=document.getElementById('battleTitle'), battleMeta=document.getElementById('battleMeta'), battleTimer=document.getElementById('battleTimer'), battleQuestion=document.getElementById('battleQuestion'), battleChoices=document.getElementById('battleChoices'), battleProgressFill=document.getElementById('battleProgressFill'), battleEffect=document.getElementById('battleEffect');
const toast=document.getElementById('toast'), roomInfo=document.getElementById('roomInfo'), roomTitleBar=document.getElementById('roomTitleBar'), statusBar=document.getElementById('statusBar');
const initialRoomCode=new URLSearchParams(location.search).get('code');if(initialRoomCode){roomCodeInput.value=initialRoomCode.trim().toUpperCase().slice(0,4);}
const infoNickname=document.getElementById('infoNickname');
const countdownOverlay=document.getElementById('countdownOverlay'), countdownText=document.getElementById('countdownText');
const teamWrap=document.getElementById('teamWrap'), teamSection=document.getElementById('teamSection'), colorWrap=document.getElementById('colorWrap'), colorHelp=document.getElementById('colorHelp'), leaveBtn=document.getElementById('leaveBtn'), topLeaveBtn=document.getElementById('topLeaveBtn');
const resultOverlay=document.getElementById('resultOverlay'), resultCard=document.getElementById('resultCard'), resultTitle=document.getElementById('resultTitle'), resultText=document.getElementById('resultText'), resultConfirmBtn=document.getElementById('resultConfirmBtn');
const backBtn=document.getElementById('backBtn');
const touchMovePad=document.getElementById('touchMovePad');
const mapZoomOutBtn=document.getElementById('mapZoomOutBtn'), mapZoomInBtn=document.getElementById('mapZoomInBtn'), mapZoomValue=document.getElementById('mapZoomValue');
let studentMapScale=1;
function applyStudentMapScale(){document.documentElement.style.setProperty('--student-map-scale', String(studentMapScale));if(mapZoomValue)mapZoomValue.textContent=Math.round(studentMapScale*100)+'%';}
function changeStudentMapScale(delta){studentMapScale=Math.max(0.85,Math.min(1.35,Number((studentMapScale+delta).toFixed(2))));applyStudentMapScale();}
if(mapZoomOutBtn)mapZoomOutBtn.onclick=(ev)=>{ev.stopPropagation();changeStudentMapScale(-0.1);};
if(mapZoomInBtn)mapZoomInBtn.onclick=(ev)=>{ev.stopPropagation();changeStudentMapScale(0.1);};
applyStudentMapScale();
let toastTimer=null;
function setGameActive(active){document.body.classList.toggle('remap-game-active', !!active);}
function setupTouchMovePad(){
  if(!touchMovePad)return;
  const knob=touchMovePad.querySelector('.joyKnob');
  const radius=58;
  const deadZone=7;
  let activeId=null;
  let originX=0, originY=0;
  const isTouchLike=()=>window.matchMedia('(pointer: coarse)').matches || window.innerWidth<=900;
  const clear=()=>{
    activeId=null;
    state.touchDx=0;
    state.touchDy=0;
    touchMovePad.classList.remove('active');
    if(knob)knob.style.transform='translate(0px,0px)';
  };
  const update=(clientX,clientY)=>{
    const rawX=clientX-originX;
    const rawY=clientY-originY;
    const dist=Math.hypot(rawX,rawY);
    if(dist<deadZone){
      state.touchDx=0;
      state.touchDy=0;
      if(knob)knob.style.transform='translate(0px,0px)';
      return;
    }
    const clamped=Math.min(radius,dist);
    const nx=rawX/dist;
    const ny=rawY/dist;
    const knobX=nx*clamped;
    const knobY=ny*clamped;
    // 모바일 조이스틱은 버튼 조작처럼 일정한 속도로 움직이게 한다.
    // 손가락이 중심에서 조금만 벗어나도 방향은 유지하고, 속도는 기본 이동속도와 맞춘다.
    state.touchDx=Number(nx.toFixed(3));
    state.touchDy=Number(ny.toFixed(3));
    if(knob)knob.style.transform=`translate(${knobX}px,${knobY}px)`;
  };
  const canStart=(ev)=>{
    if(!isTouchLike())return false;
    if(!document.body.classList.contains('remap-game-active'))return false;
    if(gameScreen.style.display!=='grid')return false;
    if(state.gameStatus==='finished'||state.gameStatus==='countdown')return false;
    if(battleOverlay.style.display==='flex'||resultOverlay.style.display==='flex'||countdownOverlay.style.display==='flex')return false;
    return ev.clientX <= window.innerWidth*0.78;
  };
  const start=(ev)=>{
    if(!canStart(ev))return;
    ev.preventDefault();
    activeId=ev.pointerId;
    originX=ev.clientX;
    originY=ev.clientY;
    touchMovePad.style.left=originX+'px';
    touchMovePad.style.top=originY+'px';
    touchMovePad.classList.add('active');
    if(knob)knob.style.transform='translate(0px,0px)';
    update(ev.clientX,ev.clientY);
    try{gameScreen.setPointerCapture(ev.pointerId);}catch(e){}
  };
  const move=(ev)=>{
    if(activeId!==ev.pointerId)return;
    ev.preventDefault();
    update(ev.clientX,ev.clientY);
  };
  const end=(ev)=>{
    if(activeId!==null&&activeId!==ev.pointerId)return;
    clear();
  };
  gameScreen.addEventListener('pointerdown',start,{passive:false});
  gameScreen.addEventListener('pointermove',move,{passive:false});
  gameScreen.addEventListener('pointerup',end,{passive:false});
  gameScreen.addEventListener('pointercancel',end,{passive:false});
  window.addEventListener('blur',clear);
  window.addEventListener('orientationchange',clear);
}

function setupMobileLeaveDock(){
  const left=document.getElementById('studentLeft');
  const right=document.getElementById('studentRight');
  const leaveWrap=document.querySelector('#studentLeft .leaveWrap, #studentRight .leaveWrap');
  if(!left||!right||!leaveWrap)return;
  const marker=document.createComment('leave-wrap-home');
  if(!leaveWrap.__homeMarker){
    leaveWrap.parentNode.insertBefore(marker, leaveWrap);
    leaveWrap.__homeMarker=marker;
  }
  const update=()=>{
    const mobileLandscape=window.matchMedia('(orientation: landscape) and (pointer: coarse)').matches;
    if(mobileLandscape){
      if(leaveWrap.parentNode!==right)right.appendChild(leaveWrap);
      leaveWrap.classList.add('mobileLeaveDock');
    }else{
      const home=leaveWrap.__homeMarker;
      if(home&&home.parentNode&&leaveWrap.parentNode!==home.parentNode){
        home.parentNode.insertBefore(leaveWrap, home.nextSibling);
      }
      leaveWrap.classList.remove('mobileLeaveDock');
    }
  };
  update();
  window.addEventListener('resize',update);
  window.addEventListener('orientationchange',()=>setTimeout(update,100));
}
setupMobileLeaveDock();
setupTouchMovePad();
function showToast(msg, position='bottom', tone='neutral'){const posClass=position==='center'?'center':position==='feedback'?'feedback':'bottom';toast.textContent=msg;toast.className=posClass + (tone==='success'?' success':tone==='error'?' error':'');toast.style.display='block';if(toastTimer)clearTimeout(toastTimer);const duration=(position==='center'||position==='feedback')?1200:2200;toastTimer=setTimeout(()=>toast.style.display='none', duration)}
function pulseCountdownText(value){countdownText.className=value==='START'?'start':'';countdownText.textContent=value;countdownText.style.animation='none';void countdownText.offsetWidth;countdownText.style.animation='countPulse .82s ease-out';}
function startCountdownOverlay(seconds=4){if(state.countdownActive)return;state.countdownActive=true;const seq=[];for(let n=Math.max(1,seconds-1);n>=1;n--){seq.push(String(n));}seq.push('START');let idx=0;countdownOverlay.style.display='flex';pulseCountdownText(seq[0]||'START');if(state.countdownTimer)clearInterval(state.countdownTimer);state.countdownTimer=setInterval(()=>{idx+=1;if(idx>=seq.length){clearInterval(state.countdownTimer);state.countdownTimer=null;state.countdownActive=false;countdownOverlay.style.display='none';countdownText.className='';return;}pulseCountdownText(seq[idx]);},1000);}function stopGameLoop(){state.gameLoopRunning=false;if(state.animationFrameId!==null){cancelAnimationFrame(state.animationFrameId);state.animationFrameId=null;}state.lastFrameTs=0;}function startGameLoop(){stopGameLoop();state.gameLoopRunning=true;state.animationFrameId=requestAnimationFrame(gameLoop);}function clearPlayTimers(){if(state.countdownTimer)clearInterval(state.countdownTimer);state.countdownTimer=null;state.countdownActive=false;if(state.timerHandle)clearInterval(state.timerHandle);state.timerHandle=null;if(state.autoResultHide)clearTimeout(state.autoResultHide);state.autoResultHide=null;}
function buildEmptyQuestions(count){return Array.from({length:count},()=>({text:'',choices:['','','',''],answer:0}))}
function ensureQuestionCount(count){const required=Math.max(0,Number(count)||0);while(state.questions.length<required){state.questions.push({text:'',choices:['','','',''],answer:0});}if(state.questions.length>required){state.questions=state.questions.slice(0,required);}}
function renderTeams(count=4){teamWrap.innerHTML=''; ['A','B','C','D','E'].slice(0,count).forEach(t=>{const b=document.createElement('button');b.className='teamBtn team-'+t+(state.selectedTeam===t?' active':'');b.textContent=t+'팀';b.style.background=TEAM_COLORS[t];b.style.borderColor='rgba(255,255,255,.54)';b.style.color='#fff';b.style.boxShadow=state.selectedTeam===t?'0 12px 24px rgba(15,31,58,.22), 0 0 0 3px rgba(255,255,255,.82)':'0 8px 18px rgba(15,31,58,.14)';b.onclick=()=>{state.selectedTeam=t;renderTeams(count)};teamWrap.appendChild(b);});}
function renderColors(){colorWrap.innerHTML=''; const colorNames=['ReMap 파랑','하늘','진파랑','남색','청록','민트','초록','라임','노랑','호박','주황','살구','연빨강','빨강','진빨강','핑크','연보라','보라','진보라','마젠타','갈색','흰색','검정']; CHAR_COLORS.forEach((c,idx)=>{const b=document.createElement('button');b.className='colorBtn'+(state.selectedColor===c?' active':'');b.style.background=c;b.title=colorNames[idx]||c;b.onclick=()=>{state.selectedColor=c;renderColors()};colorWrap.appendChild(b);});}
function renderQuestionEditor(){
  questionsList.innerHTML='';
  const required=state.roomInfo?.question_count||0;
  document.getElementById('requiredCount').textContent=`문제 ${required}개 필수`;
  if(!state.questions.length){questionsList.innerHTML='<div class="empty">방 정보를 먼저 확인하세요.</div>';return;}
  state.questions.forEach((q,idx)=>{
    const div=document.createElement('div');
    div.className='qitem';
    div.style.animationDelay=(idx*0.05)+'s';
    const choices=[1,2,3,4].map((n,i)=>`<div class="questionChoiceRow"><span class="choiceBadge">${n}</span><input data-field="choice" data-cidx="${i}" data-idx="${idx}" placeholder="보기 ${n}" value="${escapeHtml(q.choices[i]||'')}" /><label class="answerRadioLabel"><input type="radio" name="ans_${idx}" data-field="answer" data-idx="${idx}" value="${i}" ${q.answer===i?'checked':''}/><span>정답</span></label></div>`).join('');
    div.innerHTML=`<div class="qitemHead"><strong><svg class="ic" aria-hidden="true"><use href="#ic-pencil"/></svg>문제 ${idx+1}</strong><span class="badge">필수</span></div><textarea data-field="text" data-idx="${idx}" rows="2" placeholder="문제 내용을 입력하세요">${escapeHtml(q.text||'')}</textarea>${choices}`;
    questionsList.appendChild(div);
  });
  document.querySelectorAll('[data-field="text"]').forEach(el=>el.oninput=e=>state.questions[Number(el.dataset.idx)].text=e.target.value);
  document.querySelectorAll('[data-field="choice"]').forEach(el=>el.oninput=e=>state.questions[Number(el.dataset.idx)].choices[Number(el.dataset.cidx)]=e.target.value);
  document.querySelectorAll('[data-field="answer"]').forEach(el=>el.onchange=e=>state.questions[Number(el.dataset.idx)].answer=Number(e.target.value));
}

const PLAYER_SESSION_LATEST_KEY='remap_player_session_latest_v2';
function playerSessionKey(roomCode,roundId){return `remap_player_session_v2_${String(roomCode||'').toUpperCase()}_${Number(roundId||0)}`;}
function savePlayerSession(){
  try{
    if(!state.playerId||!state.reconnectToken||!state.roomCode||!state.roundId)return;
    const data={playerId:state.playerId,reconnectToken:state.reconnectToken,roomCode:state.roomCode,roundId:Number(state.roundId),nickname:state.nickname,ts:Date.now()};
    const key=playerSessionKey(data.roomCode,data.roundId);
    localStorage.setItem(key,JSON.stringify(data));
    localStorage.setItem(PLAYER_SESSION_LATEST_KEY,JSON.stringify({key,roomCode:data.roomCode,roundId:data.roundId,ts:data.ts}));
  }catch(e){}
}
function clearPlayerSession(roomCode=state.roomCode,roundId=state.roundId){
  try{
    const code=String(roomCode||'').toUpperCase();const rid=Number(roundId||0);
    if(code&&rid)localStorage.removeItem(playerSessionKey(code,rid));
    const latestRaw=localStorage.getItem(PLAYER_SESSION_LATEST_KEY);
    if(latestRaw){const latest=JSON.parse(latestRaw);if((!code||String(latest.roomCode||'').toUpperCase()===code)&&(!rid||Number(latest.roundId||0)===rid)){localStorage.removeItem(PLAYER_SESSION_LATEST_KEY);}}
  }catch(e){}
}
function loadPlayerSession(){
  try{
    const pointerRaw=localStorage.getItem(PLAYER_SESSION_LATEST_KEY);if(!pointerRaw)return null;
    const pointer=JSON.parse(pointerRaw);const raw=localStorage.getItem(pointer.key||'');if(!raw){localStorage.removeItem(PLAYER_SESSION_LATEST_KEY);return null;}
    const data=JSON.parse(raw);if(!data||!data.playerId||!data.reconnectToken||!data.roomCode||!Number(data.roundId)){return null;}
    if(Date.now()-Number(data.ts||0)>1000*60*60*6){localStorage.removeItem(pointer.key);localStorage.removeItem(PLAYER_SESSION_LATEST_KEY);return null;}
    return data;
  }catch(e){return null;}
}
function stopPlayerHeartbeat(){if(state.heartbeatTimer)clearInterval(state.heartbeatTimer);state.heartbeatTimer=null;}
function startPlayerHeartbeat(){
  stopPlayerHeartbeat();
  const send=()=>{if(state.socket&&state.socket.readyState===WebSocket.OPEN&&state.playerId){try{state.socket.send(JSON.stringify({type:'heartbeat',player_id:state.playerId,round_id:state.roundId}));}catch(e){}}};
  send();state.heartbeatTimer=setInterval(send,20000);
}
function stopPendingHeartbeat(){if(state.pendingHeartbeatTimer)clearInterval(state.pendingHeartbeatTimer);state.pendingHeartbeatTimer=null;}
async function sendPendingHeartbeat(){
  if(!state.pendingId||!state.roomCode)return;
  try{const res=await fetch('/api/room/presence',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({pending_id:state.pendingId,code:state.roomCode}),keepalive:true});const data=await res.json();if(data&&data.active===false)stopPendingHeartbeat();}catch(e){}
}
function startPendingHeartbeat(){stopPendingHeartbeat();if(!state.pendingId||state.playerId)return;sendPendingHeartbeat();state.pendingHeartbeatTimer=setInterval(sendPendingHeartbeat,20000);}
function scheduleReconnect(){if(state.intentionalClose||!state.playerId||!state.reconnectToken||!state.roomCode||!state.roundId)return;clearTimeout(state.reconnectTimer);const attempt=Math.min(8,Number(state.reconnectAttempts||0)+1);state.reconnectAttempts=attempt;const delay=Math.min(6000,500*attempt);showToast('연결이 잠시 끊겼습니다. 다시 연결 중...', 'bottom');state.reconnectTimer=setTimeout(()=>connectPlayer(state.roomCode,true),delay);}
function roomInfoFromSessionMessage(msg){const room=msg.room||{};const settings=msg.settings||state.settings||{};return {title:msg.room_title||room.title||state.roomTitle||'',game_mode:room.game_mode||settings.game_mode||'solo',team_count:Number(room.team_count??settings.team_count??0),question_count:Number(settings.question_count||1),question_time_limit:Number(settings.question_time_limit||20),map_width:Number(settings.map_width||1060),map_height:Number(settings.map_height||612),map_type:settings.map_type||'open',map_label:room.map_label||(settings.map_type==='maze'?'미로형 맵':'오픈 스퀘어'),treasure_enabled:!!settings.treasure_enabled,round_id:Number(msg.round_id||room.round_id||state.roundId||1)};}
function applySessionIdentity(msg,ws){
  const oldRoom=state.roomCode;const oldRound=state.roundId;
  const nextRoom=msg.room_code||msg.room?.code||state.roomCode;const nextRound=Number(msg.round_id||msg.room?.round_id||state.roundId||1);
  if(oldRoom&&oldRound&&(String(oldRoom).toUpperCase()!==String(nextRoom).toUpperCase()||Number(oldRound)!==nextRound)){clearPlayerSession(oldRoom,oldRound);}
  state.joining=false;if(joinBtn)joinBtn.disabled=false;stopPendingHeartbeat();state.pendingId=null;
  state.playerId=msg.player_id||state.playerId;state.reconnectToken=msg.reconnect_token||state.reconnectToken;state.roundId=nextRound;
  state.settings=msg.settings||state.settings;state.roomTitle=msg.room_title||msg.room?.title||state.roomTitle;state.roomCode=nextRoom;
  state.nickname=msg.player?.nickname||state.nickname||nicknameInput.value.trim();if(state.nickname)nicknameInput.value=state.nickname;
  state.reconnectAttempts=0;state.intentionalClose=false;state.socket=ws;savePlayerSession();startPlayerHeartbeat();
}
function enterRoundPrep(msg){
  const info=roomInfoFromSessionMessage(msg);const player=msg.player||{};
  state.awaitingRoundSubmission=true;state.gameStatus='lobby';state.roomInfo=info;state.pendingId=null;
  state.questions=buildEmptyQuestions(info.question_count);state.selectedTeam=player.team||state.selectedTeam||'A';state.selectedColor=player.color||state.selectedColor||CHAR_COLORS[0];
  stopGameLoop();clearPlayTimers();setGameActive(false);state.currentBattle=null;state.players=[];state.rankings=[];state.teamRankings=[];state.battles=[];state.logs=[];state.myPlayer=null;state.renderPlayers={};state.lastFrameTs=0;
  gameScreen.style.display='none';endScreen.style.display='none';joinScreen.style.display='none';battleOverlay.style.display='none';resultOverlay.style.display='none';countdownOverlay.style.display='none';
  setRoomInfo(info,true);state.selectedTeam=player.team||state.selectedTeam||'A';state.selectedColor=player.color||state.selectedColor||CHAR_COLORS[0];if(info.game_mode==='team')renderTeams(info.team_count);else renderColors();renderQuestionEditor();
  joinBtn.textContent='문제 제출 완료';statusBar.textContent='[현재상황: 다음 게임 준비]';
}
function setupJoinedSession(msg,ws){
  applySessionIdentity(msg,ws);
  if(msg.submitted===false){enterRoundPrep(msg);return;}
  state.awaitingRoundSubmission=false;joinBtn.textContent='입장 완료';roomTitleBar.textContent='REMAP';state.renderPlayers={};state.lastFrameTs=0;resizeCanvas();prepScreen.style.display='none';joinScreen.style.display='none';endScreen.style.display='none';gameScreen.style.display='grid';document.body.classList.add('show-top-leave');setGameActive(true);render();startGameLoop();
}
function setRoomInfo(info,preserveSelection=false){
  state.roomInfo=info;state.pendingId=info.pending_id||state.pendingId;state.roomCode=roomCodeInput.value.trim().toUpperCase()||state.roomCode;state.roomTitle=info.title||'';state.roundId=Number(info.round_id||state.roundId||0);state.nickname=(nicknameInput.value.trim()||state.nickname).trim();if(state.nickname&&!nicknameInput.value.trim()){nicknameInput.value=state.nickname;}
  roomTitleBar.textContent='REMAP';document.getElementById('infoTitle').textContent=info.title||'-';document.getElementById('infoCode').textContent=state.roomCode||'-';document.getElementById('infoMode').textContent=info.game_mode==='team'?`${info.team_count}팀전`:'개인전';document.getElementById('infoQuestions').textContent=`${info.question_count}문제`;document.getElementById('infoTime').textContent=`${info.question_time_limit}초`;document.getElementById('infoMap').textContent=info.map_label||'-';infoNickname.textContent=state.nickname||nicknameInput.value.trim()||'-';if(!preserveSelection)state.selectedTeam='A';ensureQuestionCount(info.question_count);
  if(info.game_mode==='team'){teamSection.style.display='block';renderTeams(info.team_count);colorWrap.style.display='none';colorHelp.textContent='팀전에서는 캐릭터 색상이 팀별로 고정됩니다.';}else{teamSection.style.display='none';teamWrap.innerHTML='';colorWrap.style.display='grid';colorHelp.textContent='캐릭터 색상 선택';renderColors();}
  renderQuestionEditor();joinScreen.style.display='none';prepScreen.style.display='flex';document.body.classList.add('show-top-leave');if(state.pendingId&&!state.playerId)startPendingHeartbeat();
}
async function cancelPending(){stopPendingHeartbeat();if(state.pendingId){try{await fetch('/api/room/cancel_prepare',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({pending_id:state.pendingId,code:state.roomCode||roomCodeInput.value.trim().toUpperCase()}),keepalive:true});}catch(e){}state.pendingId=null;}}
async function checkRoom(){const code=roomCodeInput.value.trim().toUpperCase();const nickname=(nicknameInput.value.trim()||state.nickname).trim();if(!code){showToast('방 코드를 입력하세요.');return;}if(!nickname){showToast('닉네임을 입력하세요.');return;}state.nickname=nickname;nicknameInput.value=nickname;const res=await fetch('/api/room/prepare',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({code,nickname})});const data=await res.json();if(!data.ok){roomInfo.textContent=data.message||'입장할 수 없습니다.';showToast(data.message||'입장할 수 없습니다.');return;}state.awaitingRoundSubmission=false;joinBtn.textContent='입장 완료';roomInfo.textContent=`${data.title} · ${data.game_mode==='team'?data.team_count+'팀전':'개인전'} · ${data.question_count}문제`;setRoomInfo(data);} 
checkRoomBtn.onclick=checkRoom;
const BLOCKED_PROFANITY_TERMS=['시발','씨발','ㅅㅂ','ㅆㅂ','병신','븅신','개새끼','새끼','지랄','꺼져','좆','존나','졸라','개같','미친놈','미친년','fuck','shit'];
function normalizeProfanityText(v){return String(v||'').toLowerCase().replace(/[^0-9a-zㄱ-ㅎ가-힣]+/g,'');}
function findBlockedProfanity(v){const s=normalizeProfanityText(v);return BLOCKED_PROFANITY_TERMS.find(t=>s.includes(t))||'';}
function findQuestionProfanity(){for(let i=0;i<state.questions.length;i++){const q=state.questions[i]||{};let term=findBlockedProfanity(q.text);if(term)return {index:i+1,field:'문제',term};for(let j=0;j<(q.choices||[]).length;j++){term=findBlockedProfanity(q.choices[j]);if(term)return {index:i+1,field:`선택지 ${j+1}`,term};}}return null;}
setTimeout(()=>{const saved=loadPlayerSession();if(saved&&joinScreen.style.display!=='none'){state.playerId=saved.playerId;state.reconnectToken=saved.reconnectToken;state.roomCode=saved.roomCode;state.roundId=Number(saved.roundId||0);state.nickname=saved.nickname||'';nicknameInput.value=state.nickname||nicknameInput.value;roomCodeInput.value=state.roomCode;showToast('이전 접속을 복구합니다.','bottom');connectPlayer(state.roomCode,true);}},500);
joinBtn.onclick=()=>{
  if(state.joining){showToast('입장 처리 중입니다. 잠시만 기다려주세요.');return;}if(!state.roomInfo){showToast('먼저 방 코드를 확인하세요.');return;}
  const nick=(nicknameInput.value.trim()||state.nickname).trim();if(!nick){showToast('닉네임을 입력하세요.');return;}state.nickname=nick;nicknameInput.value=nick;
  const required=state.roomInfo.question_count;ensureQuestionCount(required);const validQuestions=state.questions.length===required&&!state.questions.some(q=>!q.text.trim()||q.choices.some(c=>!c.trim()));if(!validQuestions){showToast(`문제 ${required}개를 모두 입력하세요.`);return;}
  const bad=findQuestionProfanity();if(bad){showToast(`${bad.index}번 ${bad.field}에 사용할 수 없는 표현이 포함되어 있습니다.`);return;}state.joining=true;joinBtn.disabled=true;
  if(state.awaitingRoundSubmission&&state.playerId){if(state.socket&&state.socket.readyState===WebSocket.OPEN){state.socket.send(JSON.stringify({type:'submit_round',round_id:state.roundId,team:state.selectedTeam,color:state.selectedColor,questions:state.questions}));}else{state.joining=false;joinBtn.disabled=false;showToast('서버에 다시 연결한 뒤 제출합니다. 잠시 기다려주세요.');scheduleReconnect();}return;}
  connectPlayer(state.roomCode);
};
async function goBackToJoin(){if(state.playerId){leaveToHome(true);return;}await cancelPending();setGameActive(false);prepScreen.style.display='none';joinScreen.style.display='flex';state.roomInfo=null;state.questions=[];state.roundId=0;document.body.classList.remove('show-top-leave');roomTitleBar.textContent='REMAP';}
backBtn.onclick=goBackToJoin;
function connectPlayer(code,resume=false){
  const wsUrl=new URL('/ws/player',location.href);wsUrl.protocol=location.protocol==='https:'?'wss:':'ws:';const ws=new WebSocket(wsUrl.href);state.intentionalClose=false;
  ws.onopen=()=>{if(resume&&state.playerId&&state.reconnectToken&&state.roundId){ws.send(JSON.stringify({type:'resume',room_code:code,player_id:state.playerId,reconnect_token:state.reconnectToken,round_id:state.roundId}));}else{ws.send(JSON.stringify({type:'join',pending_id:state.pendingId,room_code:code,team:state.selectedTeam,color:state.selectedColor,nickname:state.nickname||nicknameInput.value.trim(),questions:state.questions}));}};
  ws.onmessage=(ev)=>{
    const msg=JSON.parse(ev.data);
    if(msg.type==='error'){
      state.joining=false;if(joinBtn)joinBtn.disabled=false;showToast(msg.message,'bottom','error');state.intentionalClose=true;
      if(resume){const oldRoom=state.roomCode,oldRound=state.roundId;clearPlayerSession(oldRoom,oldRound);state.playerId=null;state.reconnectToken=null;state.roundId=0;state.awaitingRoundSubmission=false;stopPlayerHeartbeat();gameScreen.style.display='none';prepScreen.style.display='none';endScreen.style.display='none';joinScreen.style.display='flex';document.body.classList.remove('show-top-leave');}
      try{ws.close();}catch(e){}
    }else if(msg.type==='joined'||msg.type==='resumed'){
      setupJoinedSession(msg,ws);if(msg.type==='resumed')showToast(msg.submitted===false?'연결이 복구되었습니다. 새 문제를 입력하세요.':'연결이 복구되었습니다.','bottom','success');
    }else if(msg.type==='next_round'){
      applySessionIdentity(msg,ws);enterRoundPrep(msg);showToast(msg.message||'다음 게임 문제를 입력하세요.','center','success');
    }else if(msg.type==='state'){
      const prevStatus=state.gameStatus;state.players=msg.players;state.rankings=msg.rankings;state.teamRankings=msg.team_rankings;state.settings=msg.settings;state.battles=msg.battles;state.gameStatus=msg.game_status;state.roundId=Number(msg.round_id||state.roundId||0);state.remainingTime=msg.remaining_time;state.logs=msg.student_logs||msg.logs||[];state.mapWalls=msg.map_walls||[];state.treasureChests=msg.treasure_chests||[];state.roomTitle=msg.room.title;roomTitleBar.textContent='REMAP';statusBar.textContent=`[현재상황: ${msg.game_status==='countdown'?'시작 카운트다운':msg.game_status==='running'?'게임 진행 중':msg.game_status==='finished'?'게임 종료':state.awaitingRoundSubmission?'다음 게임 준비':'준비 중'}]`;if(msg.game_status==='countdown'&&prevStatus!=='countdown'){startCountdownOverlay(msg.countdown_remaining||4)}syncRenderPlayers(msg.players);state.myPlayer=state.players.find(p=>p.id===state.playerId)||null;if(gameScreen.style.display==='grid'){resizeCanvas();if(state.gameLoopRunning)renderHud();else render();}
    }else if(msg.type==='positions'){
      const updates=new Map((msg.players||[]).map(p=>[String(p.id||''),p]));state.players=state.players.map(p=>Object.assign(p,updates.get(String(p.id||''))||{}));if(Number.isFinite(Number(msg.remaining_time)))state.remainingTime=Number(msg.remaining_time);syncRenderPlayers(state.players);state.myPlayer=state.players.find(p=>p.id===state.playerId)||null;if(state.gameLoopRunning&&gameScreen.style.display==='grid'){renderHud();}
    }else if(msg.type==='battle_intro'){showBattleIntro(msg)}else if(msg.type==='battle_question'){startBattleQuestion(msg)}else if(msg.type==='treasure_question'){startTreasureQuestion(msg)}else if(msg.type==='battle_feedback'){showAnswerFeedback(msg)}else if(msg.type==='battle_result'){showBattleResult(msg)}else if(msg.type==='treasure_result'){showTreasureResult(msg)}else if(msg.type==='battle_cancelled'){clearInterval(state.timerHandle);state.timerHandle=null;state.currentBattle=null;battleOverlay.style.display='none';battleEffect.style.display='none';resultOverlay.style.display='none';showToast(msg.message||'상대 연결이 끊겨 배틀이 취소되었습니다.','center','error');}else if(msg.type==='game_end'){showEndScreen(msg)}else if(msg.type==='reset'){clearPlayerSession();showToast(msg.message||'방이 초기화되었습니다.');leaveToHome(false);}else if(msg.type==='heartbeat_ack'){/* 연결 유지 확인 */}
  };
  ws.onerror=()=>{};
  ws.onclose=()=>{if(!state.playerId){state.joining=false;if(joinBtn)joinBtn.disabled=false;}if(state.socket===ws){state.socket=null;stopPlayerHeartbeat();stopGameLoop();const joinedView=gameScreen.style.display==='grid'||prepScreen.style.display==='flex'||endScreen.style.display==='flex';if(!state.intentionalClose&&joinedView&&state.playerId){scheduleReconnect();}}};
}
function leaveToHome(send=true){
  state.joining=false;if(joinBtn)joinBtn.disabled=false;state.intentionalClose=true;clearTimeout(state.reconnectTimer);stopPlayerHeartbeat();stopPendingHeartbeat();const oldRoom=state.roomCode,oldRound=state.roundId;clearPlayerSession(oldRoom,oldRound);stopGameLoop();clearPlayTimers();
  if(send&&state.socket&&state.socket.readyState===WebSocket.OPEN){try{state.socket.send(JSON.stringify({type:'leave'}));}catch(e){}}if(state.socket){try{state.socket.close();}catch(e){}}
  state.socket=null;state.playerId=null;state.reconnectToken=null;state.roundId=0;state.awaitingRoundSubmission=false;state.myPlayer=null;state.players=[];state.rankings=[];state.teamRankings=[];state.battles=[];state.logs=[];state.keys={};state.currentBattle=null;setGameActive(false);gameScreen.style.display='none';prepScreen.style.display='none';endScreen.style.display='none';joinScreen.style.display='flex';document.body.classList.remove('show-top-leave');battleOverlay.style.display='none';resultOverlay.style.display='none';countdownOverlay.style.display='none';state.pendingId=null;state.nickname='';state.roomInfo=null;state.renderPlayers={};state.lastFrameTs=0;joinBtn.textContent='입장 완료';statusBar.textContent='[현재상황: 준비 중]';roomTitleBar.textContent='REMAP';
}
document.getElementById('endHomeBtn').onclick=()=>leaveToHome(true);leaveBtn.onclick=()=>leaveToHome(true);if(topLeaveBtn)topLeaveBtn.onclick=async()=>{if(prepScreen.style.display==='flex'){await goBackToJoin();}else{leaveToHome(true);}};
window.addEventListener('pagehide',()=>{if(state.pendingId&&state.roomCode&&!state.playerId){try{navigator.sendBeacon(`/api/room/cancel_prepare_beacon?code=${encodeURIComponent(state.roomCode)}&pending_id=${encodeURIComponent(state.pendingId)}`,'');}catch(e){}}});
function resizeCanvas(){if(!state.settings)return;const w=Number(state.settings.map_width)||1060;const h=Number(state.settings.map_height)||612;if(canvas.width!==w)canvas.width=w;if(canvas.height!==h)canvas.height=h;document.documentElement.style.setProperty('--map-aspect',String(w/h));if(state.settings.background_data_url){if(!state.bgImage||state.bgImage.src!==state.settings.background_data_url){const img=new Image();img.onload=()=>{if(!state.gameLoopRunning)render();};img.src=state.settings.background_data_url;state.bgImage=img;}}else if(state.bgImage){state.bgImage=null;}}
function formatTime(sec){const m=Math.floor(sec/60);const s=sec%60;return `${m}:${String(s).padStart(2,'0')}`}
function syncRenderPlayers(players){const seen=new Set();(players||[]).forEach(p=>{seen.add(p.id);const current=state.renderPlayers[p.id];if(current){current.targetX=p.x;current.targetY=p.y;current.nickname=p.nickname;current.color=p.color;current.team=p.team;current.state=p.state;current.direction=p.direction;current.score=p.score;}else{state.renderPlayers[p.id]={x:p.x,y:p.y,targetX:p.x,targetY:p.y,nickname:p.nickname,color:p.color,team:p.team,state:p.state,direction:p.direction,score:p.score,id:p.id};}});Object.keys(state.renderPlayers).forEach(id=>{if(!seen.has(id)){delete state.renderPlayers[id];}})}
function getRenderablePlayers(){return state.players.map(p=>{const ghost=state.renderPlayers[p.id]||{x:p.x,y:p.y,targetX:p.x,targetY:p.y};const follow=0.50;ghost.x += (ghost.targetX-ghost.x)*follow;ghost.y += (ghost.targetY-ghost.y)*follow;state.renderPlayers[p.id]=Object.assign(ghost,{targetX:p.x,targetY:p.y,nickname:p.nickname,color:p.color,team:p.team,state:p.state,direction:p.direction,score:p.score,id:p.id});return {...p,x:ghost.x,y:ghost.y};});}
function drawScene(){
  if(state.settings){resizeCanvas();}
  const myId=state.playerId;
  const teamMode=!!(state.settings&&state.settings.game_mode==='team');
  const solved=new Set((state.myPlayer&&state.myPlayer.treasure_solved_ids)||[]);
  RemapWorld.paintScene(ctx,{
    width:canvas.width,height:canvas.height,
    bgImage:state.bgImage,
    walls:state.mapWalls||[],
    chests:state.treasureChests||[],
    solvedIds:solved,
    battles:state.battles||[],
    players:getRenderablePlayers(),
    time:(performance.now?performance.now():Date.now()),
    playerOptions:function(p){
      const isMe=!!myId&&p.id===myId;
      const alreadyBattled=!isMe&&Array.isArray(p.battled_ids)&&p.battled_ids.includes(myId);
      const bodyColor=alreadyBattled?'#9aa6b4':(p.color||'#3f8fe0');
      return {isMe:isMe,alreadyBattled:alreadyBattled,bodyColor:bodyColor,
              mascot:getPlayerMascot(bodyColor),
              teamLabel:(teamMode&&p.team)?(' ['+p.team+']'):''};
    }
  });
}
function renderHud(){const me=state.myPlayer;const teamMode=state.settings&&state.settings.game_mode==='team';const statusText=state.gameStatus==='running'?(me&&me.state==='battling'?'배틀 중':'이동 중'):state.gameStatus==='countdown'?'시작 준비':state.gameStatus==='finished'?'게임 종료':'준비 중';const rank=state.rankings.find(r=>r.player_id===state.playerId)?.rank||'-';topInfo.innerHTML=`<div class="statHero"><span class="mini">${escapeHtml(state.roomTitle||'ReMap')}</span><strong>${escapeHtml(me?me.nickname:'-')}</strong></div>${teamMode?`<div class="rankItem"><span><svg class="ic" aria-hidden="true"><use href="#ic-flag"/></svg>팀</span><strong>${escapeHtml(me&&me.team?me.team+'팀':'-')}</strong></div>`:''}<div class="rankItem"><span><svg class="ic" aria-hidden="true"><use href="#ic-star"/></svg>점수</span><strong>${Number(me?me.score:0)}</strong></div><div class="rankItem"><span><svg class="ic" aria-hidden="true"><use href="#ic-trophy"/></svg>현재 순위</span><strong>${escapeHtml(rank)}위</strong></div><div class="rankItem"><span><svg class="ic" aria-hidden="true"><use href="#ic-timer"/></svg>남은 시간</span><strong>${formatTime(state.remainingTime)}</strong></div><div class="rankItem"><span><svg class="ic" aria-hidden="true"><use href="#ic-bolt"/></svg>상태</span><strong>${escapeHtml(statusText)}</strong></div>`;rankingList.innerHTML=state.rankings.length?state.rankings.map(r=>`<div class="rankItem"><span>${Number(r.rank)||'-'}. ${escapeHtml(r.nickname)}${teamMode&&r.team?` <span class=\"mini\">(${escapeHtml(r.team)})</span>`:''}</span><strong>${Number(r.score||0)}</strong></div>`).join(''):'<div class="mini">대기 중</div>';teamRankingList.innerHTML=teamMode?(state.teamRankings.length?state.teamRankings.map(r=>`<div class="rankItem"><span>${Number(r.rank)||'-'}. ${escapeHtml(r.team)}팀</span><strong>${Number(r.score||0)}</strong></div>`).join(''):'<div class="mini">팀 정보 없음</div>'):'<div class="mini">개인전 모드</div>';battleList.innerHTML=state.battles.length?state.battles.map(b=>`<div class="battleItem"><span>${(b.players||[]).map(escapeHtml).join(' vs ')}</span><strong>${Number(b.progress||0)}/${Number(b.total||0)}</strong></div>`).join(''):'<div class="empty">진행 중인 배틀 없음</div>';logList.innerHTML=state.logs.length?state.logs.slice().reverse().map(l=>`<div class="logItem"><span>${escapeHtml(l.time)}</span><span>${escapeHtml(l.message)}</span></div>`).join(''):'<div class="empty">아직 배틀 기록이 없습니다.</div>';}
function render(){drawScene();renderHud();}

function hexToRgb(hex){const clean=(hex||'#3f8fe0').replace('#','');const normalized=clean.length===3?clean.split('').map(c=>c+c).join(''):clean;const n=parseInt(normalized,16);return {r:(n>>16)&255,g:(n>>8)&255,b:n&255};}
function darkenColor(hex, factor=0.22){const {r,g,b}=hexToRgb(hex);return `rgb(${Math.max(0,Math.floor(r*(1-factor)))},${Math.max(0,Math.floor(g*(1-factor)))},${Math.max(0,Math.floor(b*(1-factor)))})`;}
function lightenColor(hex, factor=0.18){const {r,g,b}=hexToRgb(hex);return `rgb(${Math.min(255,Math.floor(r+(255-r)*factor))},${Math.min(255,Math.floor(g+(255-g)*factor))},${Math.min(255,Math.floor(b+(255-b)*factor))})`;}
function alphaColor(hex, alpha){const {r,g,b}=hexToRgb(hex);return `rgba(${r},${g},${b},${alpha})`;}
const playerMascotCache={};
function getPlayerMascot(color){const key=normalizeCharacterColor(color);if(!playerMascotCache[key]){const img=new Image();img.onload=()=>render();img.onerror=()=>{playerMascotCache[key]=null;};img.src=buildCharacterSvgUrl(key);playerMascotCache[key]=img;}return playerMascotCache[key];}

function roundRect(x,y,w,h,r,fill,stroke){ctx.beginPath();ctx.moveTo(x+r,y);ctx.arcTo(x+w,y,x+w,y+h,r);ctx.arcTo(x+w,y+h,x,y+h,r);ctx.arcTo(x,y+h,x,y,r);ctx.arcTo(x,y,x+w,y,r);ctx.closePath();if(fill)ctx.fill();if(stroke)ctx.stroke()}
function gameLoop(ts=0){if(!state.gameLoopRunning){state.animationFrameId=null;return;}if(!state.lastFrameTs)state.lastFrameTs=ts;state.lastFrameTs=ts;if(gameScreen.style.display==='grid'){drawScene();}if(state.socket&&state.socket.readyState===1&&gameScreen.style.display==='grid'&&state.gameStatus!=='finished'&&state.gameStatus!=='countdown'){let dx=0,dy=0;if(state.keys['arrowleft']||state.keys['a']||state.keys['KeyA'])dx-=1;if(state.keys['arrowright']||state.keys['d']||state.keys['KeyD'])dx+=1;if(state.keys['arrowup']||state.keys['w']||state.keys['KeyW'])dy-=1;if(state.keys['arrowdown']||state.keys['s']||state.keys['KeyS'])dy+=1;if(state.touchDx||state.touchDy){dx=state.touchDx;dy=state.touchDy;}else{const len=Math.hypot(dx,dy);if(len>1){dx/=len;dy/=len;}}if(dx||dy){const now=performance.now?performance.now():Date.now();const moveInterval=1000/20;if(!state.lastMoveSentAt||now-state.lastMoveSentAt>=moveInterval){state.lastMoveSentAt=now;state.socket.send(JSON.stringify({type:'move',dx:Number(dx.toFixed(3)),dy:Number(dy.toFixed(3))}))}}else{state.lastMoveSentAt=0;}}state.animationFrameId=requestAnimationFrame(gameLoop)}
window.addEventListener('keydown',e=>{const k=(e.key||'').toLowerCase();if(k)state.keys[k]=true;if(e.code)state.keys[e.code]=true;});window.addEventListener('keyup',e=>{const k=(e.key||'').toLowerCase();if(k)state.keys[k]=false;if(e.code)state.keys[e.code]=false;});window.addEventListener('blur',()=>{state.keys={};});
function setBattleProgress(index,total){const pct=total?Math.max(0,Math.min(100,((index-1)/total)*100)):0;if(battleProgressFill)battleProgressFill.style.width=pct+'%'}
function showBattleIntro(msg){battleOverlay.style.display='flex';battleCard.className='intro';battleTitle.textContent='배틀 시작';battleMeta.textContent='잠시 후 문제가 나타납니다';battleTimer.textContent='VS';battleTimer.parentElement.classList.remove('hurry');setBattleProgress(1,1);battleQuestion.className='battleVsWrap';const myColor=(state.myPlayer&&state.myPlayer.color)||state.selectedColor||'#3f8fe0';
  const foe=(state.players||[]).find(p=>p.nickname===msg.opponent&&p.id!==state.playerId);
  const foeColor=(foe&&foe.color)||'#e8513f';
  const face=(c,n)=>`<div class="vsAvatar"><img src="${escapeHtml(buildCharacterSvgUrl(c))}" alt="${escapeHtml(n)} 캐릭터"></div>`;
  battleQuestion.innerHTML=`<div class="battleVsStage"><div class="vsSide me">${face(myColor,msg.me)}<div class="vsName">${escapeHtml(msg.me)}</div><div class="vsRole">나</div></div><div class="vsStamp">VS</div><div class="vsSide foe">${face(foeColor,msg.opponent)}<div class="vsName">${escapeHtml(msg.opponent)}</div><div class="vsRole">상대</div></div></div><div class="battleVsSub">상대가 만든 문제를 풀어 승부를 겨뤄요</div>`;battleChoices.innerHTML='';clearInterval(state.timerHandle);state.lastBattleIntroTs=Date.now();}
function startBattleQuestion(msg){const waitAfterIntro=Math.max(0,850-(Date.now()-(state.lastBattleIntroTs||0)));const waitAfterFeedback=Math.max(0,620-(Date.now()-(state.lastFeedbackTs||0)));const delay=Math.max(waitAfterIntro,waitAfterFeedback);if(delay>0){setTimeout(()=>startBattleQuestion(msg),delay);return;}state.currentBattle={battleId:msg.battle_id,index:msg.index,total:msg.total,remaining:msg.time_limit,startTs:Date.now(),answered:false};battleOverlay.style.display='flex';battleCard.className='';battleQuestion.className='battleQuestionBox';battleTitle.textContent=`${msg.opponent} 와 퀴즈 배틀`;battleMeta.textContent=`${msg.index}/${msg.total} 문제`;setBattleProgress(msg.index,msg.total);battleQuestion.textContent=msg.question.text;battleChoices.innerHTML='';msg.question.choices.forEach((c,i)=>{const btn=document.createElement('button');btn.className='choice';btn.dataset.index=String(i);btn.innerHTML=`<span class="choiceNo">${i+1}</span><span class="choiceText"></span>`;btn.querySelector('.choiceText').textContent=c;btn.onclick=()=>submitAnswer(i);battleChoices.appendChild(btn)});updateBattleTimer();clearInterval(state.timerHandle);state.timerHandle=setInterval(()=>{if(!state.currentBattle)return;state.currentBattle.remaining-=1;updateBattleTimer();if(state.currentBattle.remaining<=0){clearInterval(state.timerHandle)}},1000)}
function startTreasureQuestion(msg){state.currentBattle={mode:'treasure',chestId:msg.chest_id,index:1,total:1,remaining:msg.time_limit,startTs:Date.now(),answered:false};battleOverlay.style.display='flex';battleCard.className='';battleQuestion.className='battleQuestionBox';battleTitle.textContent='보물상자 문제';battleMeta.textContent=`보물상자 ${Number(msg.index)||''} · ${Number(msg.score||0)}점`;setBattleProgress(1,1);battleQuestion.textContent=msg.question.text;battleChoices.innerHTML='';msg.question.choices.forEach((c,i)=>{const btn=document.createElement('button');btn.className='choice';btn.dataset.index=String(i);btn.innerHTML=`<span class="choiceNo">${i+1}</span><span class="choiceText"></span>`;btn.querySelector('.choiceText').textContent=c;btn.onclick=()=>submitAnswer(i);battleChoices.appendChild(btn)});updateBattleTimer();clearInterval(state.timerHandle);state.timerHandle=setInterval(()=>{if(!state.currentBattle)return;state.currentBattle.remaining-=1;updateBattleTimer();if(state.currentBattle.remaining<=0){clearInterval(state.timerHandle)}},1000)}
function updateBattleTimer(){const remain=state.currentBattle?.remaining ?? 0;battleTimer.textContent=`${remain}초`;battleTimer.parentElement.classList.toggle('hurry',remain<=5&&remain>0);if(state.currentBattle&&state.currentBattle.total){setBattleProgress(state.currentBattle.index,state.currentBattle.total)}}
function submitAnswer(selected){if(!state.currentBattle||!state.socket||state.currentBattle.answered)return;state.currentBattle.answered=true;const timeUsed=Math.min(state.settings.question_time_limit,Math.round((Date.now()-state.currentBattle.startTs)/1000));battleChoices.querySelectorAll('.choice').forEach(btn=>{btn.classList.add('locked');btn.disabled=true;if(Number(btn.dataset.index)===selected)btn.classList.add('selected');});if(state.currentBattle.mode==='treasure'){state.socket.send(JSON.stringify({type:'treasure_answer',chest_id:state.currentBattle.chestId,selected,time_used:timeUsed}));}else{state.socket.send(JSON.stringify({type:'answer',battle_id:state.currentBattle.battleId,selected,time_used:timeUsed}));}battleMeta.textContent='채점 중...';}
function showAnswerFeedback(msg){state.lastFeedbackTs=Date.now();const selected=msg.selected;battleChoices.querySelectorAll('.choice').forEach(btn=>{const idx=Number(btn.dataset.index);if(selected!==null&&idx===Number(selected)){btn.classList.remove('selected');btn.classList.add(msg.correct?'correct':'wrong');}});battleEffect.textContent=msg.timed_out?'시간 초과!':msg.correct?'정답!':'오답!';battleEffect.className=msg.correct?'success':'error';if(state.effectTimer)clearTimeout(state.effectTimer);state.effectTimer=setTimeout(()=>{battleEffect.style.display='none';battleEffect.className='';},650);}
function showBattleResult(msg){clearTimeout(state.autoResultHide);resultOverlay.style.display='flex';resultCard.className='resultCard '+(msg.result==='win'?'win':msg.result==='lose'?'lose':'draw');resultTitle.textContent=msg.result==='win'?'승리!':msg.result==='lose'?'패배':'무승부';resultText.innerHTML=`상대: <strong>${escapeHtml(msg.opponent)}</strong><br>내 정답: ${Number(msg.my_correct||0)} / 상대 정답: ${Number(msg.opponent_correct||0)}<br>현재 점수: <strong>${Number(msg.my_score||0)}</strong>`;battleOverlay.style.display='none';battleEffect.style.display='none';battleEffect.className='';state.currentBattle=null;resultConfirmBtn.onclick=()=>{resultOverlay.style.display='none'};state.autoResultHide=setTimeout(()=>{resultOverlay.style.display='none'},2800)}
function showTreasureResult(msg){
  // celebrate on the map where the chest actually is, then show the card
  try{
    // the server's treasure_result carries chest_index, not chest_id, so match
    // on the index first and fall back to the id we stored when it opened
    const openedId=state.currentBattle&&state.currentBattle.chestId;
    const chests=state.treasureChests||[];
    const chest=chests.find(ch=>Number(ch.index)===Number(msg.chest_index))
             || chests.find(ch=>ch.id===(msg.chest_id||openedId));
    if(chest&&window.RemapWorld){
      RemapWorld.burst({
        type:'treasure', x:Number(chest.x)||0, y:Number(chest.y)||0,
        win:!!msg.correct, life:msg.correct?1500:1100,
        text:msg.correct?('+'+Number(msg.points||0)+'점'):(msg.timed_out?'시간 초과':'아쉬워요'),
      });
    }
  }catch(e){}
  clearTimeout(state.autoResultHide);resultOverlay.style.display='flex';resultCard.className='resultCard '+(msg.correct?'win':'lose');resultTitle.textContent=msg.correct?'O 보물상자 획득 성공':'X 보물상자 획득 실패';const line=msg.correct?`+${Number(msg.points||0)}점 획득`:(msg.timed_out?'시간 초과':'정답: '+escapeHtml(msg.answer_text||''));resultText.innerHTML=`보물상자 ${Number(msg.chest_index)||''}<br><strong>${line}</strong><br>현재 점수: <strong>${Number(msg.score||0)}</strong>`;battleOverlay.style.display='none';battleEffect.style.display='none';battleEffect.className='';state.currentBattle=null;resultConfirmBtn.onclick=()=>{resultOverlay.style.display='none'};state.autoResultHide=setTimeout(()=>{resultOverlay.style.display='none'},2800)}
function escapeHtml(value){return String(value??'').replace(/[&<>'"]/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[ch]))}
function ordinalMedal(rank){return rank===1?'<svg class="ic" aria-hidden="true"><use href="#ic-trophy"/></svg>':rank<=3?'<svg class="ic" aria-hidden="true"><use href="#ic-medal"/></svg>':'<svg class="ic" aria-hidden="true"><use href="#ic-star"/></svg>'}
function normalizeCharacterColor(color){const raw=String(color||'').trim();const cleaned=raw.replace(/[^0-9a-fA-F]/g,'');if(cleaned.length===3){return cleaned.split('').map(ch=>ch+ch).join('').toLowerCase();}if(cleaned.length>=6){return cleaned.slice(0,6).toLowerCase();}return '3f8fe0';}
function buildCharacterSvgUrl(color){return `/character/${normalizeCharacterColor(color)}.svg`; }
function applyPodiumMascotTint(winnerColor){
  document.querySelectorAll('#endScreen .podiumCharacterImg[data-color]').forEach(img=>{
    img.src=buildCharacterSvgUrl(img.dataset.color||'#3f8fe0');
  });
  // 상단 헤더 마스코트를 1위 학생 색상으로 통일
  const mascotColor=winnerColor||'#3f8fe0';
  const leftMascot=document.getElementById('headerMascotLeft');
  const rightMascot=document.getElementById('headerMascotRight');
  if(leftMascot) leftMascot.src=buildCharacterSvgUrl(mascotColor);
  if(rightMascot) rightMascot.src=buildCharacterSvgUrl(mascotColor);
}
function podiumSlot(player,rank){
  if(!player){return `<div class="podiumSpot rank${rank}"><div class="emptyPodium">${rank}위<br>참가자 없음</div></div>`}
  const team=`<div class="podiumMeta">${player.team?escapeHtml(player.team)+'팀 · ':''}정답 ${player.correct_count??0}개</div>${wdlChips(player)}`;
  const bodyColor=player.color||'#3f8fe0';
  const darkColor=darkenColor(bodyColor,0.48);
  const lightColor=lightenColor(bodyColor,0.18);
  return `<div class="podiumSpot rank${rank}">
    ${rank===1?'<div class="winnerGlow"></div><div class="winnerCrown" aria-hidden="true"><svg class="ic" aria-hidden="true"><use href="#ic-crown"/></svg></div><div class="winnerConfetti"><span class="confettiPiece"></span><span class="confettiPiece"></span><span class="confettiPiece"></span><span class="confettiPiece"></span><span class="confettiPiece"></span><span class="confettiPiece"></span><span class="confettiPiece"></span><span class="confettiPiece"></span><span class="confettiPiece"></span><span class="confettiPiece"></span><span class="confettiPiece"></span><span class="confettiPiece"></span></div>':''}
    <div class="podiumCharacter" style="--pc:${escapeHtml(bodyColor)};--pc-dark:${escapeHtml(darkColor)};--pc-light:${escapeHtml(lightColor)}" aria-label="${escapeHtml(player.nickname)} 캐릭터">
      <img class="podiumCharacterImg" src="${escapeHtml(buildCharacterSvgUrl(bodyColor))}" data-color="${escapeHtml(bodyColor)}" alt="${escapeHtml(player.nickname)} 캐릭터">
    </div>
    <div class="medalBadge">${ordinalMedal(rank)} ${rank}위</div>
    <div class="podiumName">${escapeHtml(player.nickname)}</div>
    ${team}
    <div class="podiumScore">${Number(player.score||0)}점</div>
    <div class="podiumBase">${rank}</div>
  </div>`;
}

function wdlChips(p){
  const w=Number(p.wins||0),d=Number(p.draws||0),l=Number(p.losses||0);
  return `<span class="wdl" title="승 ${w} · 무 ${d} · 패 ${l}"><b class="w">${w}승</b><b class="d">${d}무</b><b class="l">${l}패</b></span>`;
}
function renderScoreRule(rule){
  const box=document.getElementById('scoreRuleStrip');
  if(!box)return;
  const r=rule||{win:3,draw:1,lose:0};
  box.innerHTML=`<span>점수 규칙</span><b class="win">승리 ${Number(r.win)}점</b><span>·</span><b class="draw">무승부 ${Number(r.draw)}점</b><span>·</span><b class="lose">패배 ${Number(r.lose)}점</b><span>→ 최종 점수 = 승리 수 × ${Number(r.win)} + 무승부 수 × ${Number(r.draw)}</span>`;
}
function playEndTransition(){
  const el=document.getElementById('endTransition');
  if(!el)return;
  el.style.display='block';
  el.classList.remove('play');
  void el.offsetWidth;
  el.classList.add('play');
  clearTimeout(state.endTransitionTimer);
  state.endTransitionTimer=setTimeout(()=>{el.style.display='none';el.classList.remove('play');},1150);
}
function showEndScreen(payload){
  playEndTransition();
  const teamRanks=payload.team_rankings||[];
  const rankings=payload.rankings||[];
  const logs=payload.logs||[];
  const playerStats=payload.player_stats||[];
  const winner=payload.winner_team;
  const mvp=rankings[0]||null;
  const best=payload.best_correct||null;
  const most=payload.most_battles||null;
  setGameActive(false);
  gameScreen.style.display='none';
  battleOverlay.style.display='none';
  resultOverlay.style.display='none';
  countDownSafeHide();
  endScreen.style.display='block';document.body.classList.add('show-top-leave');
  renderScoreRule(payload.score_rule);
  const byRank={};
  rankings.slice(0,3).forEach(r=>{byRank[Number(r.rank)]=r});
  const podiumHtml=rankings.length?`<h3 class="awardSectionTitle"><svg class="ic" aria-hidden="true"><use href="#ic-trophy"/></svg>개인 시상대</h3><div class="podiumStage">${podiumSlot(byRank[2],2)}${podiumSlot(byRank[1],1)}${podiumSlot(byRank[3],3)}</div>`:`<h3 class="awardSectionTitle"><svg class="ic" aria-hidden="true"><use href="#ic-trophy"/></svg>개인 시상대</h3><div class="emptyPodium">아직 결과가 없습니다.</div>`;
  const fullList=playerStats.map((p,idx)=>`<div class="rankItem"><span>${idx+1}. ${escapeHtml(p.nickname)}${p.team?` <span class="mini">(${escapeHtml(p.team)})</span>`:''}${wdlChips(p)}<br><span class="mini">정답 ${p.correct_count}/${p.answer_count} · 배틀 ${p.battles_played}회</span></span><strong>${Number(p.score||0)}점</strong></div>`).join('')||'<div class="empty">참가자 기록이 없습니다.</div>';
  document.getElementById('finalRanks').innerHTML=podiumHtml+`<h3 class="awardSectionTitle" style="margin-top:16px"><svg class="ic" aria-hidden="true"><use href="#ic-list"/></svg>전체 개인 순위</h3><div class="fullRankList">${fullList}</div>`;
  const winnerColor=(byRank[1]&&byRank[1].color)||'#3f8fe0';
  applyPodiumMascotTint(winnerColor);
  document.getElementById('finalTeamRanks').innerHTML=winner?`<div class="teamAwardBanner"><div class="teamAwardIcon"><svg class="ic" aria-hidden="true"><use href="#ic-trophy"/></svg></div><div class="teamAwardText"><span class="mini">팀전 우승</span><strong>${escapeHtml(winner.team)}팀</strong><span>${Number(winner.score||0)}점으로 우승!</span></div></div>`:`<div class="teamAwardBanner"><div class="teamAwardIcon"><svg class="ic" aria-hidden="true"><use href="#ic-flag"/></svg></div><div class="teamAwardText"><span class="mini">게임 모드</span><strong>개인전 결과</strong><span>개인 순위와 MVP를 확인해요.</span></div></div>`;
  const teamList=teamRanks.length?teamRanks.map(r=>`<div class="rankItem"><span>${r.rank}. ${escapeHtml(r.team)}팀</span><strong>${Number(r.score||0)}점</strong></div>`).join(''):'<div class="mini">팀전 순위 없음</div>';
  const mvpHtml=`<h3 class="awardSectionTitle"><svg class="ic" aria-hidden="true"><use href="#ic-star"/></svg>MVP</h3><div class="mvpGrid">
    <div class="mvpCard"><div class="mvpIcon"><svg class="ic" aria-hidden="true"><use href="#ic-crown"/></svg></div><div class="mvpText"><b>${mvp?escapeHtml(mvp.nickname):'-'}</b><span>최고 점수 MVP · ${mvp?Number(mvp.score||0):0}점</span></div></div>
    <div class="mvpCard"><div class="mvpIcon"><svg class="ic" aria-hidden="true"><use href="#ic-target"/></svg></div><div class="mvpText"><b>${best?escapeHtml(best.nickname):'-'}</b><span>가장 많이 맞힌 학생 · ${best?Number(best.correct_count||0):0}개</span></div></div>
    <div class="mvpCard"><div class="mvpIcon"><svg class="ic" aria-hidden="true"><use href="#ic-swords"/></svg></div><div class="mvpText"><b>${most?escapeHtml(most.nickname):'-'}</b><span>가장 많은 배틀 · ${most?Number(most.battles_played||0):0}회</span></div></div>
  </div><h3 class="awardSectionTitle" style="margin-top:14px"><svg class="ic" aria-hidden="true"><use href="#ic-flag"/></svg>팀 순위</h3><div>${teamList}</div>`;
  document.getElementById('finalMvp').innerHTML=mvpHtml;
  document.getElementById('finalLogs').innerHTML=logs.length?logs.slice().reverse().map(l=>`<div class="logItem"><span>${escapeHtml(l.time)}</span><span>${escapeHtml(l.message)}</span></div>`).join(''):'<div class="mini">배틀 기록 없음</div>';
  statusBar.textContent='[현재상황: 게임 종료]';
}
function countDownSafeHide(){try{countdownOverlay.style.display='none';}catch(e){}if(state.countdownTimer)clearInterval(state.countdownTimer);state.countdownTimer=null;state.countdownActive=false;}
</script>
</body>
</html>
"""

TEACHER_HTML = """
<!doctype html>
<html lang='ko'>
<head>
<meta charset='utf-8'/>
<meta name='viewport' content='width=device-width, initial-scale=1'/>
<title>ReMap 교사</title>
<style>
__REMAP_CSS__
</style>
</head>
<body>
__RM_SPRITE__
__RM_WORLD__
<div class='topbar'>
  <div class='brand'><svg class="ic" aria-hidden="true"><use href="#ic-remap"/></svg>ReMap</div>
  <div id='roomTitleBar' class='roomTitle'>REMAP</div>
  <div class='topActions'>
    <div id='statusBar' class='statusBadge'>[현재상황: 준비 중]</div>
    <button id='settingsBtn' class='settingsTopBtn' type='button' title='Gemini API 키와 시스템 상태 설정'><svg class="ic" aria-hidden="true"><use href="#ic-gear"/></svg>AI 설정</button>
  </div>
</div>
<section id='createScreen'>
  <div class='createCard'>
    <div class='lobbyHead'>
      <div class='lobbyMark'><svg class="ic" aria-hidden="true"><use href="#ic-remap"/></svg></div>
      <div>
        <h1>게임 로비</h1>
        <div class='mini'>오늘의 ReMap 게임을 만듭니다. 방을 만들면 바로 맵 운영 화면으로 넘어갑니다.</div>
      </div>
    </div>
    <div class='createGrid'>
      <div class='lobbyBar full'><svg class="ic" aria-hidden="true"><use href="#ic-signpost"/></svg><span>1. 방 정보</span></div>
      <div class='row full teacherRoomMetaRow'><div class='field'><label>방 제목</label><input id='room_title' value='REMAP 방제목'></div><div class='field'><label>방장</label><input id='teacher_owner' value='' placeholder='예: 교사1'></div></div>
      <div class='lobbyBar full'><svg class="ic" aria-hidden="true"><use href="#ic-grid"/></svg><span>2. 게임 방식</span></div>
      <div class='field'><label><svg class="ic" aria-hidden="true"><use href="#ic-users"/></svg>게임 모드</label><input id='game_mode' type='hidden' value='solo'><div class='modeButtons'><button type='button' class='modeBtn active' data-mode='solo'>개인전</button><button type='button' class='modeBtn' data-mode='team'>팀전</button></div></div>
      <div id='teamCountWrap' class='field'><label><svg class="ic" aria-hidden="true"><use href="#ic-flag"/></svg>팀 수</label><input id='team_count' type='number' min='2' max='5' value='4'></div>
      <div class='field full'><label><svg class="ic" aria-hidden="true"><use href="#ic-map"/></svg>맵 종류</label><input id='map_type' type='hidden' value='open'><div class='mapButtons'><button type='button' class='mapBtn active' data-map='open'>오픈 스퀘어<small>넓은 자유 이동형</small></button><button type='button' class='mapBtn' data-map='maze'>미로형 맵<small>벽을 피해 만나는 구조</small></button></div></div>
      <div class='field full treasureModeBox'><div class='treasureModeHeader'><div><label class='treasureSectionLabel'><svg class="ic" aria-hidden="true"><use href="#ic-chest"/></svg>추가 모드 · 보물상자</label><div class='treasureHint'>선생님이 낸 핵심 문제를 맵 안의 보물상자에 숨깁니다.</div></div><input id='treasure_enabled' type='checkbox' hidden><div class='treasureModeButtons' role='group' aria-label='보물상자 문제 모드'><button type='button' class='treasureModeBtn active' data-treasure='off'>보물상자 OFF</button><button type='button' class='treasureModeBtn' data-treasure='on'>보물상자 ON</button></div></div><div id='treasureConfig' class='treasureConfig'><div class='treasureTopRow'><div class='field'><label><svg class="ic" aria-hidden="true"><use href="#ic-chest"/></svg>보물 문제 수</label><input id='treasure_count' type='number' min='1' max='12' value='1'></div><div class='treasureHint'>모든 학생이 각 보물상자를 1번씩 풀 수 있습니다. 정답 시 보물 점수가 총점에 더해집니다.</div></div><div id='treasureEditor' class='treasureEditor'></div></div></div>
      <div class='helpBox full teamFixedBox'><b><svg class="ic" aria-hidden="true"><use href="#ic-flag"/></svg>팀전 색상 고정</b><div class='teamLegend'><span class='teamChip team-A'>A 파랑</span><span class='teamChip team-B'>B 빨강</span><span class='teamChip team-C'>C 노랑</span><span class='teamChip team-D'>D 초록</span><span class='teamChip team-E'>E 회색</span></div></div>
      <div class='lobbyBar full'><svg class="ic" aria-hidden="true"><use href="#ic-target"/></svg><span>3. 세부 규칙</span></div>
      <div class='row full teacherSettingsGrid'>
        <div class='field'><label>배틀 문제 수</label><input id='question_count' type='number' min='1' value='1'></div>
        <div class='field'><label>문제당 제한시간(초)</label><input id='question_time_limit' type='number' value='20'></div>
        <div class='field'><label>총 게임 시간(초)</label><input id='total_game_time' type='number' value='180'></div>
        <div class='field'><label>이동 속도</label><input id='player_speed' type='number' step='0.1' value='7.5'></div>
        <div class='field'><label>맵 너비</label><input id='map_width' type='number' value='1060'></div>
        <div class='field'><label>맵 높이</label><input id='map_height' type='number' value='612'></div>
        <div class='field'><label>승점</label><input id='score_win' type='number' value='3'></div>
        <div class='field'><label>무승부</label><input id='score_draw' type='number' value='1'></div>
        <div class='field'><label>패배</label><input id='score_lose' type='number' value='0'></div>
        <div class='field'><label>배경 이미지</label><input id='bgFile' type='file' accept='image/*'></div>
      </div>
    </div>
    <div class='createActions'><button id='createBtn'>방 생성</button><button id='clearBgPreBtn' type='button' class='ghost'>기본 배경 복원</button></div>
    <div class='teacherFooterRow'>
      <div class='mascotLineup teacherMascotLineup' role='img' aria-label='ReMap 캐릭터 5종'><img src='/character/3f8fe0.svg' alt='' style='--i:0'><img src='/character/e8513f.svg' alt='' style='--i:1'><img src='/character/ffd341.svg' alt='' style='--i:2'><img src='/character/2f9e4f.svg' alt='' style='--i:3'><img src='/character/8a6ad0.svg' alt='' style='--i:4'></div>
      <div class='teacherFooterMeta'>
        <div class='teacherMusicPanel' aria-label='교사용 음악 모드'><button type='button' class='musicToggleBtn off'><svg class="ic" aria-hidden="true"><use href="#ic-sound-off"/></svg>음악모드 OFF</button><label class='musicVolumeLabel'>음량 <input type='range' class='musicVolume' min='0' max='100' value='35'></label><span class='musicHint'>교사 화면에서만 재생</span></div>
        <div class='teacherCredit'><div class='creditHeadline'>문제를 만드는 학생, 배움의 주체가 되다</div><div class='creditSubtitle'>- 학생 주도형 복습 소프트웨어 ReMap의 개발 및 적용 -</div><div class='creditScope'>연구 적용 대상: 고등학교 1·2학년<br>활용 가능 대상: 초·중·고 전 학년 · 활용 교과: 전 교과</div></div>
      </div>
    </div>
  </div>
</section>
<section id='operateScreen'>
  <div class='opHeader'>
    <div class='panel codeBox'>
      <div class='codeTextBlock'>
        <span class='inviteKicker'><svg class="ic" aria-hidden="true"><use href="#ic-users"/></svg>친구들을 초대하세요</span>
        <div id='codeValue' class='codeValue'>----</div>
        <div id='studentJoinUrl' class='joinUrl'>학생 접속 주소 준비 중</div>
        <div class='accessActions'><button id='copyStudentUrlBtn' type='button' class='ghost'><svg class="ic" aria-hidden="true"><use href="#ic-copy"/></svg>주소 복사</button></div>
      </div>
      <div class='qrPanel'>
        <img id='joinQr' class='joinQr' alt='학생 입장 QR 코드'>
        <div class='qrCaption'><svg class="ic" aria-hidden="true"><use href="#ic-qr"/></svg>카메라로 스캔</div>
      </div>
    </div>
    <div class='panel summaryPanel'><div class='headerMeta'><div class='miniCard primary'><span class='mini'>상태</span><strong id='stateValue'>준비 중</strong></div><div class='miniCard compact'><span class='mini'>참가자</span><strong id='playerCountValue'>0명</strong></div><div class='miniCard primary'><span class='mini'>남은 시간</span><strong id='remainValue'>3:00</strong></div><div class='miniCard compact'><span class='mini'>팀별 인원</span><strong id='teamCountValue'>-</strong></div><div class='miniCard compact'><span class='mini'>미제출</span><strong id='unsubmittedValue'>0명</strong></div></div><div class='opButtons' id='opButtons'>
        <button id='startBtn'><svg class="ic" aria-hidden="true"><use href="#ic-play"/></svg>게임 시작</button>
        <button id='endBtn' class='danger'><svg class="ic" aria-hidden="true"><use href="#ic-stop"/></svg>게임 종료</button>
        <button id='ceremonyBtn' class='ceremonyBtn' type='button'><svg class="ic" aria-hidden="true"><use href="#ic-trophy"/></svg>시상식 보기</button>
        <button id='resetBtn' class='ghost'><svg class="ic" aria-hidden="true"><use href="#ic-refresh"/></svg>다음 게임 준비</button>
        <button id='exportQuestionsBtn' class='soft'><svg class="ic" aria-hidden="true"><use href="#ic-download"/></svg>엑셀 다운로드</button>
        <button id='aiReviewBtn' class='soft' type='button'><svg class="ic" aria-hidden="true"><use href="#ic-bulb"/></svg>AI 문제 검토</button>
        <button id='newRoomBtn' class='soft'><svg class="ic" aria-hidden="true"><use href="#ic-plus"/></svg>새 방 설정</button>
      </div><div class='teacherMusicPanel' aria-label='교사용 음악 모드'><button type='button' class='musicToggleBtn off'><svg class="ic" aria-hidden="true"><use href="#ic-sound-off"/></svg>음악모드 OFF</button><label class='musicVolumeLabel'>음량 <input type='range' class='musicVolume' min='0' max='100' value='35'></label><span class='musicHint'>교사 화면에서만 재생</span></div></div>
  </div>
  <div class='opMain'>
    <div class='col leftCol'>
      <div class='panel'><h3 class='sectionTitle'>방 설정 요약</h3><div id='roomBox'></div></div>
      <div class='panel'><h3 class='sectionTitle'>참가 / 제출 현황</h3><div id='participantBox'></div></div>
    </div>
    <div class='centerCol'>
      <div class='panel mapPanel'>
        <div class='mapHeader'><div class='mapTitleWrap'><h3><svg class="ic" aria-hidden="true"><use href="#ic-map"/></svg>실시간 맵</h3><div class='mini'>학생 위치와 막힌 구역을 한눈에 확인합니다.</div></div><button id='clearBgLiveBtn' class='ghost flat'><svg class="ic" aria-hidden="true"><use href="#ic-refresh"/></svg>기본 배경</button></div>
        <div class='mapWrap'><div id='teacherMapZoomControls' class='teacherMapZoomControls' aria-label='교사용 맵 크기 조절'><button id='teacherMapZoomOutBtn' type='button'>−</button><span id='teacherMapZoomValue'>75%</span><button id='teacherMapZoomInBtn' type='button'>＋</button></div><canvas id='teacherCanvas' width='1060' height='612'></canvas></div>
      </div>
    </div>
    <div class='col rightCol'>
      <div class='panel'><h3 class='sectionTitle'>개인 순위</h3><div id='rankingBox'></div></div>
      <div class='panel'><h3 class='sectionTitle'>팀 순위</h3><div id='teamRankingBox'></div></div>
      <div class='panel'><h3 class='sectionTitle'>배틀 진행률</h3><div id='battleBox'></div></div>
      <div class='panel treasureSummaryPanel'><h3 class='sectionTitle'>보물상자 현황</h3><div id='treasureSummaryBox'><div class='mini'>보물상자 모드를 켜면 풀이 현황이 표시됩니다.</div></div></div>
      <div class='panel aiReviewPanel'><h3 class='sectionTitle'>AI 문제 검토</h3><div class='mini'>AI는 최종 판정이 아니라 교사용 참고 의견만 표시합니다.</div><div id='aiReviewBox' class='aiReviewBox'><div class='mini'>[AI 문제 검토] 버튼을 누르면 학생 제출 문제를 검토합니다.</div></div></div><div class='panel'><h3 class='sectionTitle'>로그</h3><div id='logBox'></div></div>
    </div>
  </div>
</section>
<div id='settingsModal' class='settingsModal' aria-hidden='true'>
  <div class='settingsCard' role='dialog' aria-modal='true' aria-labelledby='settingsTitle'>
    <button id='settingsClose' class='settingsClose' type='button' aria-label='설정 닫기'>×</button>
    <h2 id='settingsTitle' class='settingsTitle'><svg class="ic" aria-hidden="true"><use href="#ic-gear"/></svg>ReMap 설정</h2>
    <div class='settingsLead'>AI 문제 검토, 학생 접속 주소, 서버 상태를 한곳에서 확인합니다. API 키는 학생 화면으로 전송되지 않습니다.</div>
    <span id='versionBadge' class='versionBadge'>ReMap 상태 확인 중</span>
    <div class='settingsGrid'>
      <section class='settingsSection'>
        <h3><svg class="ic" aria-hidden="true"><use href="#ic-bulb"/></svg>AI 문제 검토</h3>
        <div id='aiConnectionStatus' class='settingsStatus warn'>AI 상태 확인 중</div>
        <label for='geminiApiKeyInput'>Gemini API 키</label>
        <div class='apiKeyWrap'><input id='geminiApiKeyInput' type='password' autocomplete='off' placeholder='새 API 키를 입력하세요'><button id='toggleApiKeyBtn' type='button' class='ghost'>보기</button></div>
        <label for='geminiModelSelect'>사용 모델</label>
        <div class='modelSelectWrap'><select id='geminiModelSelect'><option value=''>API 키로 모델 목록을 불러오세요</option></select><button id='refreshAiModelsBtn' type='button' class='ghost'>모델 불러오기</button></div>
        <div id='currentModelHint' class='settingsNote'>현재 사용 모델 확인 중</div>
        <label class='persistRow'><input id='persistApiKeyInput' type='checkbox'> 이 PC에 API 키 저장</label>
        <div id='localOnlyHint' class='localOnlyHint'>Render에서는 API 키를 서버 환경변수 GEMINI_API_KEY로 관리합니다.</div>
        <div class='settingsButtons'><button id='openApiPageBtn' type='button' class='ghost'>API 발급</button><button id='testAiBtn' type='button' class='soft'>연결 테스트</button><button id='saveAiSettingsBtn' type='button'>적용</button><button id='clearAiKeyBtn' type='button' class='danger'>저장 키 삭제</button></div>
        <div class='settingsNote'>기본값은 실행 중에만 유지됩니다. 저장을 선택한 Windows PC에서는 현재 Windows 계정에 묶어 암호화해 보관합니다.</div>
      </section>
      <section class='settingsSection'>
        <h3><svg class="ic" aria-hidden="true"><use href="#ic-link"/></svg>학생 접속 주소</h3>
        <div class='settingsStatus'>교사용 화면의 QR 코드 또는 주소 복사를 이용해 학생에게 접속 정보를 안내합니다.</div>
        <div class='settingsButtons'><button id='settingsCopyStudentUrlBtn' type='button'>주소 복사</button></div>
        <div id='settingsStudentUrl' class='settingsNote'>학생 접속 주소 확인 중</div>
      </section>
      <section class='settingsSection full'>
        <h3><svg class="ic" aria-hidden="true"><use href="#ic-pulse"/></svg>시스템 상태</h3>
        <div id='diagGrid' class='diagGrid'><div class='diagItem'><span>서버</span><strong>확인 중</strong></div></div>
        <div id='diagNote' class='settingsNote'></div>
      </section>
    </div>
  </div>
</div>
<div id='qrModal' class='qrModal' aria-hidden='true'>
  <div class='qrModalCard' role='dialog' aria-modal='true' aria-labelledby='qrModalTitle'>
    <button id='qrModalClose' class='qrModalClose' type='button' aria-label='QR 확대 닫기'>×</button>
    <div id='qrModalTitle' class='qrModalTitle'><svg class="ic" aria-hidden="true"><use href="#ic-qr"/></svg>학생 입장 QR</div>
    <div id='qrModalCode' class='qrModalCode'>----</div>
    <img id='qrModalImg' class='qrModalImg' alt='확대된 학생 입장 QR 코드'>
    <div id='qrModalUrl' class='qrModalUrl'>학생 접속 주소 준비 중</div>
    <div class='qrModalHint'>학생 스마트폰 카메라로 이 QR을 스캔하세요.</div>
  </div>
</div>
<script>__RM_WORLD_JS__</script>
<script>
let bgDataUrl=null,currentState=null,editingRoom=false,lastGameEndPayload=null;
const createScreen=document.getElementById('createScreen'),operateScreen=document.getElementById('operateScreen');
const statusBar=document.getElementById('statusBar'),roomTitleBar=document.getElementById('roomTitleBar'),roomBox=document.getElementById('roomBox'),participantBox=document.getElementById('participantBox'),rankingBox=document.getElementById('rankingBox'),teamRankingBox=document.getElementById('teamRankingBox'),battleBox=document.getElementById('battleBox'),logBox=document.getElementById('logBox'),aiReviewBox=document.getElementById('aiReviewBox');
const teacherMusic={
  enabled: localStorage.getItem('remapTeacherMusicMode')==='on',
  volume: Math.max(0,Math.min(1,Number(localStorage.getItem('remapTeacherMusicVolume')||'0.35'))),
  current:null,
  lastPhase:null,
  lastFinishedRoom:null
};
const teacherMusicTracks={
  wait:new Audio('/static/rm_wait_sound.mp3'),
  main:new Audio('/static/rm_main_sound.mp3'),
  win:new Audio('/static/rm_win_sound.mp3')
};
teacherMusicTracks.wait.loop=true;teacherMusicTracks.main.loop=true;teacherMusicTracks.win.loop=false;
Object.values(teacherMusicTracks).forEach(a=>{a.preload='auto';a.volume=teacherMusic.volume;});
function updateMusicControls(message){
  document.querySelectorAll('.musicToggleBtn').forEach(btn=>{btn.innerHTML=teacherMusic.enabled?'<svg class="ic" aria-hidden="true"><use href="#ic-sound-on"/></svg>음악모드 ON':'<svg class="ic" aria-hidden="true"><use href="#ic-sound-off"/></svg>음악모드 OFF';btn.classList.toggle('off',!teacherMusic.enabled);});
  document.querySelectorAll('.musicVolume').forEach(sl=>{sl.value=String(Math.round(teacherMusic.volume*100));});
  if(message){document.querySelectorAll('.musicHint').forEach(el=>{el.textContent=message;});}
  else{document.querySelectorAll('.musicHint').forEach(el=>{el.textContent=teacherMusic.enabled?'교사 화면에서만 재생':'음악모드 버튼을 누르면 재생';});}
}
function setTeacherMusicVolume(value){teacherMusic.volume=Math.max(0,Math.min(1,Number(value)/100));localStorage.setItem('remapTeacherMusicVolume',String(teacherMusic.volume));Object.values(teacherMusicTracks).forEach(a=>a.volume=teacherMusic.volume);updateMusicControls();}
function stopTeacherMusic(){Object.values(teacherMusicTracks).forEach(a=>{try{a.pause();a.currentTime=0;}catch(e){}});teacherMusic.current=null;}
function playTeacherTrack(name,{loop=true,restart=false}={}){
  if(!teacherMusic.enabled)return;
  const audio=teacherMusicTracks[name];if(!audio)return;
  Object.entries(teacherMusicTracks).forEach(([k,a])=>{if(k!==name){try{a.pause();a.currentTime=0;}catch(e){}}});
  audio.loop=loop;audio.volume=teacherMusic.volume;
  if(restart||teacherMusic.current!==name){try{audio.currentTime=0;}catch(e){}}
  teacherMusic.current=name;
  const promise=audio.play();
  if(promise&&typeof promise.catch==='function'){
    promise.catch(()=>{updateMusicControls('음악 재생 대기: 음악모드 버튼을 눌러주세요');});
  }
}
function syncTeacherMusic(status, force=false){
  if(!teacherMusic.enabled)return;
  if(status==='running'||status==='countdown'){
    teacherMusic.lastPhase='main';
    playTeacherTrack('main',{loop:true,restart:force||teacherMusic.current!=='main'});
  }else if(status==='finished'){
    const roomKey=(currentState&&currentState.room&&currentState.room.code)||teacherRoomCode||'room';
    if(force||teacherMusic.lastPhase!=='finished'||teacherMusic.lastFinishedRoom!==roomKey){
      teacherMusic.lastPhase='finished';teacherMusic.lastFinishedRoom=roomKey;
      playTeacherTrack('win',{loop:false,restart:true});
    }
  }else if(status==='lobby'||status==='idle'||status==='ready'||status==='waiting'||status==='countdown_ready'){
    teacherMusic.lastPhase='wait';
    playTeacherTrack('wait',{loop:true,restart:force||teacherMusic.current!=='wait'});
  }
}
function setTeacherMusicEnabled(enabled){teacherMusic.enabled=!!enabled;localStorage.setItem('remapTeacherMusicMode',teacherMusic.enabled?'on':'off');if(!teacherMusic.enabled){stopTeacherMusic();}else{syncTeacherMusic((currentState&&currentState.game_status)||'lobby',true);}updateMusicControls();}
document.querySelectorAll('.musicToggleBtn').forEach(btn=>btn.addEventListener('click',()=>setTeacherMusicEnabled(!teacherMusic.enabled)));
document.querySelectorAll('.musicVolume').forEach(sl=>sl.addEventListener('input',e=>setTeacherMusicVolume(e.target.value)));
updateMusicControls();

const canvas=document.getElementById('teacherCanvas'),ctx=canvas.getContext('2d');let bgImage=null;
const teacherMapZoomOutBtn=document.getElementById('teacherMapZoomOutBtn'), teacherMapZoomInBtn=document.getElementById('teacherMapZoomInBtn'), teacherMapZoomValue=document.getElementById('teacherMapZoomValue');
let teacherMapScale=(window.matchMedia && window.matchMedia('(max-width: 820px) and (orientation: landscape) and (pointer: coarse)').matches)?0.75:1;
function applyTeacherMapScale(){document.documentElement.style.setProperty('--teacher-map-scale', String(teacherMapScale));if(teacherMapZoomValue)teacherMapZoomValue.textContent=Math.round(teacherMapScale*100)+'%';}
function changeTeacherMapScale(delta){teacherMapScale=Math.max(0.55,Math.min(1.15,Number((teacherMapScale+delta).toFixed(2))));applyTeacherMapScale();}
if(teacherMapZoomOutBtn)teacherMapZoomOutBtn.onclick=(ev)=>{ev.stopPropagation();changeTeacherMapScale(-0.05);};
if(teacherMapZoomInBtn)teacherMapZoomInBtn.onclick=(ev)=>{ev.stopPropagation();changeTeacherMapScale(0.05);};
applyTeacherMapScale();
const ids=['room_title','teacher_owner','game_mode','team_count','map_type','question_count','question_time_limit','total_game_time','map_width','map_height','player_speed','score_win','score_draw','score_lose'];
const gameModeSelect=document.getElementById('game_mode');const mapTypeSelect=document.getElementById('map_type');const teamCountWrap=document.getElementById('teamCountWrap');
const modeButtons=[...document.querySelectorAll('.modeBtn')];const mapButtons=[...document.querySelectorAll('.mapBtn')];
const treasureEnabledInput=document.getElementById('treasure_enabled'),treasureConfig=document.getElementById('treasureConfig'),treasureCountInput=document.getElementById('treasure_count'),treasureEditor=document.getElementById('treasureEditor'),treasureSummaryBox=document.getElementById('treasureSummaryBox');
const treasureDraft=[];
function isTreasureEnabled(){return !!treasureEnabledInput?.checked;}
function syncTreasureModeButtons(){document.querySelectorAll('.treasureModeBtn').forEach(btn=>{btn.classList.toggle('active',(btn.dataset.treasure==='on')===isTreasureEnabled());});}
function setTreasureEnabled(enabled){if(treasureEnabledInput)treasureEnabledInput.checked=!!enabled;syncTreasureModeButtons();renderTreasureEditor();}
function ensureTreasureDraftCount(){const count=Math.max(1,Math.min(12,Number(treasureCountInput?.value||1)));while(treasureDraft.length<count){treasureDraft.push({text:'',choices:['','','',''],answer:0,score:5});}if(treasureDraft.length>count)treasureDraft.length=count;}
function renderTreasureEditor(){if(!treasureEditor||!treasureConfig)return;const enabled=isTreasureEnabled();treasureConfig.classList.toggle('active',enabled);syncTreasureModeButtons();if(!enabled){treasureEditor.innerHTML='';return;}ensureTreasureDraftCount();treasureEditor.innerHTML=treasureDraft.map((q,idx)=>`<div class='treasureItem'><div class='treasureItemHeader'><span><svg class="ic" aria-hidden="true"><use href="#ic-chest"/></svg>보물상자 ${idx+1}</span><span class='mini'>교사 출제</span></div><div class='treasureQuestionScoreRow'><textarea class='treasureQuestionInput' data-treasure-field='text' data-idx='${idx}' placeholder='보물상자 문제를 입력하세요'>${escapeHtml(q.text||'')}</textarea><div class='treasureScoreBox'><label>보물 점수</label><input data-treasure-field='score' data-idx='${idx}' type='number' min='1' max='50' value='${Number(q.score||5)}'></div></div><div class='treasureChoices'>${[1,2,3,4].map((n,i)=>`<div class='treasureChoiceRow'><span class='treasureChoiceNo'>${n}</span><input type='text' data-treasure-field='choice' data-idx='${idx}' data-cidx='${i}' placeholder='선택지 ${i+1}' value='${escapeHtml(q.choices[i]||'')}'><label class='treasureAnswerPick'><input type='radio' name='treasure_answer_${idx}' data-treasure-field='answer' data-idx='${idx}' value='${i}' ${Number(q.answer)===i?'checked':''}>정답</label></div>`).join('')}</div></div>`).join('');treasureEditor.querySelectorAll('[data-treasure-field]').forEach(el=>{el.oninput=el.onchange=()=>{const idx=Number(el.dataset.idx);const field=el.dataset.treasureField;if(!treasureDraft[idx])return;if(field==='text')treasureDraft[idx].text=el.value;else if(field==='choice')treasureDraft[idx].choices[Number(el.dataset.cidx)]=el.value;else if(field==='answer')treasureDraft[idx].answer=Number(el.value);else if(field==='score')treasureDraft[idx].score=Math.max(1,Math.min(50,Number(el.value||5)));};});}
function collectTreasureQuestions(){if(!isTreasureEnabled())return [];ensureTreasureDraftCount();return treasureDraft.map(q=>({text:(q.text||'').trim(),choices:(q.choices||[]).map(c=>(c||'').trim()),answer:Number(q.answer||0),score:Number(q.score||5)}));}
function validateTreasureQuestions(items){if(!isTreasureEnabled())return true;if(!items.length)return false;return items.every(q=>q.text&&q.choices&&q.choices.length===4&&q.choices.every(Boolean)&&Number.isFinite(q.answer)&&q.answer>=0&&q.answer<4&&Number(q.score)>0);}
document.querySelectorAll('.treasureModeBtn').forEach(btn=>btn.onclick=()=>setTreasureEnabled(btn.dataset.treasure==='on'));if(treasureEnabledInput)treasureEnabledInput.onchange=()=>setTreasureEnabled(!!treasureEnabledInput.checked);if(treasureCountInput)treasureCountInput.oninput=()=>{ensureTreasureDraftCount();renderTreasureEditor();};renderTreasureEditor();
function syncModeUI(){const isTeam=gameModeSelect.value==='team';teamCountWrap.style.display=isTeam?'block':'none';modeButtons.forEach(btn=>btn.classList.toggle('active',btn.dataset.mode===gameModeSelect.value));}
function syncMapUI(){mapButtons.forEach(btn=>btn.classList.toggle('active',btn.dataset.map===mapTypeSelect.value));}
modeButtons.forEach(btn=>btn.onclick=()=>{gameModeSelect.value=btn.dataset.mode;syncModeUI();});mapButtons.forEach(btn=>btn.onclick=()=>{mapTypeSelect.value=btn.dataset.map;syncMapUI();});syncModeUI();syncMapUI();
/* Who is already on screen, so only genuinely new arrivals get the pop. */
const rosterSeen=new Set();
function renderRoster(participants){
  if(!participants.length){
    rosterSeen.clear();
    participantBox.innerHTML='<div class="empty">학생이 들어오면 여기에 캐릭터가 나타납니다.</div>';
    return;
  }
  const ids=new Set();
  participantBox.innerHTML='<div class="rosterGrid">'+participants.map(p=>{
    const id=String(p.id||p.nickname);
    ids.add(id);
    const fresh=!rosterSeen.has(id);
    const color=p.color||'#9aa6b4';
    const cls=['rosterCard'];
    if(fresh)cls.push('justJoined');
    if(p.pending)cls.push('isPending');
    else if(p.submitted)cls.push('isReady');
    return `<div class="${cls.join(' ')}">
      <span class="rosterPuff" aria-hidden="true"></span>
      <img class="rosterAvatar" src="${escapeHtml(buildCharacterSvgUrl(color))}" alt="">
      <span class="rosterName">${escapeHtml(p.nickname)}</span>
      ${p.team?`<span class="rosterTeam team-${escapeHtml(p.team)}">${escapeHtml(p.team)}</span>`:''}
      <span class="rosterState">${p.pending?'입장 중':(p.submitted?'준비 완료':'문제 작성 중')}</span>
    </div>`;
  }).join('')+'</div>';
  rosterSeen.clear();
  ids.forEach(id=>rosterSeen.add(id));
}

/* Any number a teacher watches gets a small bump when it actually changes. */
function setStat(id,value){
  const el=document.getElementById(id);
  if(!el)return;
  const next=String(value);
  if(el.textContent===next)return;
  el.textContent=next;
  const card=el.closest('.miniCard');
  if(!card)return;
  card.classList.remove('pop');
  void card.offsetWidth;
  card.classList.add('pop');
}

function buildCharacterSvgUrl(color){
  const raw=String(color||'').replace(/[^0-9a-fA-F]/g,'');
  const hex=raw.length===3?raw.split('').map(c=>c+c).join(''):(raw.length>=6?raw.slice(0,6):'9aa6b4');
  return '/character/'+hex.toLowerCase()+'.svg';
}
function statusText(s){return s==='countdown'?'시작 대기':s==='running'?'게임 진행 중':s==='finished'?'게임 종료':s==='lobby'?'대기 중':'준비 중'}
function fmt(sec){sec=Number(sec||0);return `${Math.floor(sec/60)}:${String(sec%60).padStart(2,'0')}`}
function escapeHtml(value){return String(value??'').replace(/[&<>'"]/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[ch]))}
let lastAccessInfoCode='';
const qrModal=document.getElementById('qrModal');
const qrModalImg=document.getElementById('qrModalImg');
const qrModalCode=document.getElementById('qrModalCode');
const qrModalUrl=document.getElementById('qrModalUrl');
const qrModalClose=document.getElementById('qrModalClose');
function openQrModal(){
  const qrEl=document.getElementById('joinQr');
  const code=(document.getElementById('codeValue')?.textContent||'').trim();
  const urlText=(document.getElementById('studentJoinUrl')?.textContent||'').trim();
  if(!qrEl||!qrEl.getAttribute('src')||!qrModal)return;
  qrModalImg.src=qrEl.getAttribute('src');
  qrModalImg.alt=`${code||''} 확대 QR 코드`;
  qrModalCode.textContent=code&&code!=='----'?code:'----';
  qrModalUrl.textContent=urlText||'학생 접속 주소 준비 중';
  qrModal.classList.add('show');
  qrModal.setAttribute('aria-hidden','false');
}
function closeQrModal(){
  if(!qrModal)return;
  qrModal.classList.remove('show');
  qrModal.setAttribute('aria-hidden','true');
}
document.getElementById('joinQr')?.addEventListener('click',openQrModal);
qrModalClose?.addEventListener('click',closeQrModal);
qrModal?.addEventListener('click',e=>{if(e.target===qrModal)closeQrModal();});
window.addEventListener('keydown',e=>{if(e.key==='Escape')closeQrModal();});
async function refreshAccessInfo(code){
  code=(code||'').trim().toUpperCase();
  const urlEl=document.getElementById('studentJoinUrl');
  const qrEl=document.getElementById('joinQr');
  if(!urlEl||!qrEl)return;
  if(!code){
    lastAccessInfoCode='';
    urlEl.textContent='학생 접속 주소 준비 중';
    qrEl.removeAttribute('src');
    qrEl.alt='학생 입장 QR 코드';
    return;
  }
  if(lastAccessInfoCode===code)return;
  lastAccessInfoCode=code;
  qrEl.alt=`${code} 학생 입장 QR 코드`;
  qrEl.src=`/api/room/qr.svg?code=${encodeURIComponent(code)}&v=${Date.now()}`;
  if(qrModal&&qrModal.classList.contains('show')){qrModalImg.src=qrEl.src;qrModalCode.textContent=code;}
  urlEl.textContent='학생 접속 주소 불러오는 중...';
  const browserVisibleUrl=`${location.origin}/?code=${code}`;
  urlEl.textContent=browserVisibleUrl;
  if(qrModal&&qrModal.classList.contains('show'))qrModalUrl.textContent=browserVisibleUrl;
  try{
    const res=await fetch(`/api/access_info?code=${encodeURIComponent(code)}`,{cache:'no-store'});
    const data=await res.json();
    const apiUrl=String(data.student_url||'').trim();
    if(apiUrl){
      const parsed=new URL(apiUrl,location.origin);
      if(parsed.origin===location.origin){urlEl.textContent=parsed.href;}
    }
    if(qrModal&&qrModal.classList.contains('show'))qrModalUrl.textContent=urlEl.textContent;
  }catch(e){}
}
function applyStatusStyle(status){statusBar.classList.remove('status-running','status-finished','status-waiting');if(status==='running'){statusBar.classList.add('status-running');}else if(status==='finished'){statusBar.classList.add('status-finished');}else if(status==='lobby'||status==='countdown'){statusBar.classList.add('status-waiting');}}
function updateCeremonyButton(status){const btn=document.getElementById('ceremonyBtn');const box=document.getElementById('opButtons');const show=status==='finished';if(btn){btn.classList.toggle('show',show);}if(box){box.classList.toggle('hasCeremony',show);}}
function showCreate(){editingRoom=true;createScreen.style.display='flex';operateScreen.style.display='none';roomTitleBar.textContent='REMAP';statusBar.textContent='[현재상황: 설정 중]';applyStatusStyle('idle');updateCeremonyButton('idle')}
function showOperate(){editingRoom=false;createScreen.style.display='none';operateScreen.style.display='grid'}

function aiStatusClass(status){if(status==='통과')return 'ok';if(status==='오류 가능성')return 'bad';if(status==='확인 필요'||status==='표현 모호')return 'warn';return 'muted';}
function renderAiReviews(items,meta){
  if(!aiReviewBox)return;
  items=Array.isArray(items)?items:[];
  if(!items.length){aiReviewBox.innerHTML='<div class="mini">[AI 문제 검토] 버튼을 누르면 학생 제출 문제를 검토합니다.</div>';return;}
  const counts={};items.forEach(it=>{counts[it.status||'검토 불가']=(counts[it.status||'검토 불가']||0)+1;});
  const pillHtml=['통과','확인 필요','오류 가능성','표현 모호','검토 불가'].filter(k=>counts[k]).map(k=>`<span class="aiPill ${aiStatusClass(k)}">${escapeHtml(k)} ${counts[k]}</span>`).join('');
  const reviewedAt=meta&&meta.reviewed_at?`<div class="mini">검토 시각: ${escapeHtml(meta.reviewed_at)} · AI는 참고 의견이며 최종 판단은 교사가 확인합니다.</div>`:'<div class="mini">AI는 참고 의견이며 최종 판단은 교사가 확인합니다.</div>';
  const warningHtml=meta&&meta.warning?`<div class="mini aiReviewWarning">${escapeHtml(meta.warning)}</div>`:'';
  const rows=items.slice().sort((a,b)=>String(a.nickname||'').localeCompare(String(b.nickname||''))||Number(a.question_no||0)-Number(b.question_no||0)).map(it=>`<div class="aiReviewItem"><b>${escapeHtml(it.nickname||'-')} ${Number(it.question_no||0)}번 <span class="aiStatus ${aiStatusClass(it.status)}">${escapeHtml(it.status||'검토 불가')}</span></b><div class="mini">${escapeHtml(it.summary||'')}</div>${it.suggested_answer?`<div class="mini">추천/확인 답: ${escapeHtml(it.suggested_answer)}</div>`:''}</div>`).join('');
  aiReviewBox.innerHTML=`<div class="aiReviewSummary">${pillHtml}</div>${reviewedAt}${warningHtml}${rows}`;
}
function updateScreen(msg){const hasRoom=!!(msg.room&&msg.room.code);if(!hasRoom){createScreen.style.display='flex';operateScreen.style.display='none';roomTitleBar.textContent='REMAP';statusBar.textContent='[현재상황: 설정 전]';applyStatusStyle('idle');updateCeremonyButton('idle');return;}if(editingRoom&&!teacherRoomCode){return;}showOperate();}
document.getElementById('bgFile').onchange=(e)=>{const file=e.target.files[0];if(!file)return;const reader=new FileReader();reader.onload=()=>{bgDataUrl=reader.result;};reader.readAsDataURL(file);};
document.getElementById('clearBgPreBtn').onclick=()=>{bgDataUrl=null;document.getElementById('bgFile').value='';};
let teacherRoomCode=(new URLSearchParams(location.search).get('room')||'').trim().toUpperCase().slice(0,4);
let teacherWs=null;
function teacherApi(path){const u=new URL(path,location.href);if(teacherRoomCode)u.searchParams.set('room',teacherRoomCode);return u.href;}
function setTeacherRoomCode(code){teacherRoomCode=String(code||'').trim().toUpperCase().slice(0,4);const u=new URL(location.href);if(teacherRoomCode){u.searchParams.set('room',teacherRoomCode);}else{u.searchParams.delete('room');}history.replaceState(null,'',u.href);}

const settingsModal=document.getElementById('settingsModal');
const settingsBtn=document.getElementById('settingsBtn');
const settingsClose=document.getElementById('settingsClose');
const geminiApiKeyInput=document.getElementById('geminiApiKeyInput');
const geminiModelSelect=document.getElementById('geminiModelSelect');
const currentModelHint=document.getElementById('currentModelHint');
const refreshAiModelsBtn=document.getElementById('refreshAiModelsBtn');
const persistApiKeyInput=document.getElementById('persistApiKeyInput');
const aiConnectionStatus=document.getElementById('aiConnectionStatus');
const localOnlyHint=document.getElementById('localOnlyHint');
const diagGrid=document.getElementById('diagGrid');
let aiSettingsEditable=false;
let currentAiModel='';
let availableAiModels=[];

function triggerFileDownload(url){const link=document.createElement('a');link.href=url;link.download='';document.body.appendChild(link);link.click();link.remove();}
function currentShortcutUrl(){return teacherApi('/api/system/student_shortcut');}
function currentQrDownloadUrl(){return teacherApi('/api/system/qr.png');}
function setAiStatusBox(message,kind='warn'){aiConnectionStatus.textContent=message;aiConnectionStatus.classList.remove('ok','warn');aiConnectionStatus.classList.add(kind);}
function formatUptime(seconds){seconds=Math.max(0,Number(seconds||0));const h=Math.floor(seconds/3600),m=Math.floor((seconds%3600)/60),sec=Math.floor(seconds%60);return h?`${h}시간 ${m}분`:(m?`${m}분 ${sec}초`:`${sec}초`);}
function renderDiagnostics(data){
  const ai=data.ai||{};const tls=ai.tls||{};const music=data.music_assets||{};const selected=data.selected_room||{};
  document.getElementById('versionBadge').textContent=`ReMap 실행 환경 · ${data.runtime_label||data.runtime||'-'}`;
  const rows=[
    ['서버','정상 실행'],['WebSocket',data.websocket_ok?'정상':'확인 필요'],['실행 시간',formatUptime(data.uptime_seconds)],
    ['학생 접속',`${Number(data.player_connections||0)}명`],['교사 화면',`${Number(data.teacher_connections||0)}개`],['활성 방',`${Number(data.rooms||0)}개`],
    ['내부 IP',data.public_host||'-'],['포트',data.port||'-'],['AI',ai.configured?`사용 가능 · ${ai.source_label||''}`:'API 키 필요'],
    ['AI 인증서',tls.label||'연결 테스트 전'],['음악',music.wait&&music.main&&music.win?'3개 파일 정상':'파일 확인 필요'],['현재 방',selected.code?`${selected.code} · ${selected.players||0}명`:'미선택'],['Python',data.python||'-']
  ];
  diagGrid.innerHTML=rows.map(row=>`<div class='diagItem'><span>${escapeHtml(row[0])}</span><strong>${escapeHtml(row[1])}</strong></div>`).join('');
  document.getElementById('diagNote').textContent=data.local_settings_allowed?`저장 위치: ${data.data_dir||'-'}`:'원격 화면에서는 로컬 저장 경로와 네트워크 목록을 숨깁니다.';
  document.getElementById('settingsStudentUrl').textContent=`학생 접속: ${document.getElementById('studentJoinUrl')?.textContent||data.student_base_url||location.origin}`;
  // 'openDataFolderBtn' was dropped from the markup in an earlier version while
  // this line stayed behind, so renderDiagnostics threw and the settings panel
  // reported "설정 상태를 불러오지 못했습니다". Guarded, not removed, in case the
  // button comes back.
  const dataFolderBtn=document.getElementById('openDataFolderBtn');
  if(dataFolderBtn)dataFolderBtn.disabled=!data.local_settings_allowed;
}
function setModelOptions(models,selected){
  availableAiModels=Array.isArray(models)?models:[];
  const wanted=String(selected||currentAiModel||'').trim();
  const rows=[...availableAiModels];
  if(wanted&&!rows.some(row=>String(row.id||'')===wanted)){rows.unshift({id:wanted,display_name:wanted});}
  geminiModelSelect.innerHTML='';
  if(!rows.length){const option=document.createElement('option');option.value=wanted;option.textContent=wanted||'API 키 입력 후 모델을 자동 선택합니다';geminiModelSelect.appendChild(option);}
  else{rows.forEach(row=>{const option=document.createElement('option');option.value=String(row.id||'');option.textContent=`${row.display_name||row.id} (${row.id})`;geminiModelSelect.appendChild(option);});}
  if(wanted)geminiModelSelect.value=wanted;
  const active=geminiModelSelect.value||wanted||'자동 선택 대기';
  currentModelHint.textContent=`현재 사용 모델: ${active}${availableAiModels.length?` · 사용 가능 ${availableAiModels.length}개`:''}`;
}
function renderAiSettings(data){
  const ai=data.ai||{};aiSettingsEditable=!!data.editable;currentAiModel=ai.model||'';
  setModelOptions(availableAiModels,currentAiModel);
  persistApiKeyInput.checked=!!ai.persisted;
  geminiApiKeyInput.value='';
  geminiApiKeyInput.disabled=!aiSettingsEditable;geminiModelSelect.disabled=!aiSettingsEditable;persistApiKeyInput.disabled=!aiSettingsEditable||!ai.can_persist;
  document.getElementById('saveAiSettingsBtn').disabled=!aiSettingsEditable;
  document.getElementById('clearAiKeyBtn').disabled=!aiSettingsEditable;
  document.getElementById('toggleApiKeyBtn').disabled=!aiSettingsEditable;
  refreshAiModelsBtn.disabled=!ai.configured&&!aiSettingsEditable;
  localOnlyHint.classList.toggle('show',!aiSettingsEditable);
  if(ai.configured){const tlsLabel=(ai.tls||{}).label;setAiStatusBox(`● 사용 가능 · ${ai.source_label||''} · 현재 모델 ${ai.model||'-'}${tlsLabel?` · ${tlsLabel}`:''}`,'ok');}
  else{setAiStatusBox('○ API 키가 입력되지 않았습니다. 게임은 AI 없이 정상 작동합니다.','warn');}
}
async function loadAvailableAiModels({silent=false,useTypedKey=true}={}){
  const old=refreshAiModelsBtn.textContent;refreshAiModelsBtn.disabled=true;refreshAiModelsBtn.textContent='조회 중...';
  if(!silent)setAiStatusBox('API 키에서 사용 가능한 Gemini 모델을 확인하는 중입니다.','warn');
  try{
    const key=useTypedKey&&aiSettingsEditable?geminiApiKeyInput.value.trim():'';
    const res=await fetch('/api/system/ai_models',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({api_key:key||null})});
    const data=await res.json();if(!res.ok||!data.ok)throw new Error(data.message||'모델 목록 조회 실패');
    currentAiModel=data.selected||currentAiModel;setModelOptions(data.models||[],currentAiModel);
    if(!silent)setAiStatusBox(`● ${data.message} · 현재 사용 모델 ${geminiModelSelect.value}`,'ok');
    return data;
  }catch(e){if(!silent)setAiStatusBox(e.message||String(e),'warn');return null;}
  finally{refreshAiModelsBtn.disabled=false;refreshAiModelsBtn.textContent=old;}
}
async function refreshSettingsModal(){
  try{
    const [settingsRes,statusRes]=await Promise.all([fetch('/api/system/ai_settings',{cache:'no-store'}),fetch(teacherApi('/api/system/status'),{cache:'no-store'})]);
    const settingsData=await settingsRes.json();const statusData=await statusRes.json();
    renderAiSettings(settingsData);renderDiagnostics(statusData);if((settingsData.ai||{}).configured){loadAvailableAiModels({silent:true,useTypedKey:false});}
  }catch(e){setAiStatusBox(`설정 상태를 불러오지 못했습니다: ${e.message||e}`,'warn');}
}
function openSettingsModal(){settingsModal.classList.add('show');settingsModal.setAttribute('aria-hidden','false');refreshSettingsModal();}
function closeSettingsModal(){settingsModal.classList.remove('show');settingsModal.setAttribute('aria-hidden','true');geminiApiKeyInput.value='';}
settingsBtn?.addEventListener('click',openSettingsModal);settingsClose?.addEventListener('click',closeSettingsModal);settingsModal?.addEventListener('click',e=>{if(e.target===settingsModal)closeSettingsModal();});
document.getElementById('toggleApiKeyBtn')?.addEventListener('click',()=>{const show=geminiApiKeyInput.type==='password';geminiApiKeyInput.type=show?'text':'password';document.getElementById('toggleApiKeyBtn').textContent=show?'숨김':'보기';});
document.getElementById('openApiPageBtn')?.addEventListener('click',()=>window.open('https://aistudio.google.com/app/apikey','_blank','noopener'));
document.getElementById('saveAiSettingsBtn')?.addEventListener('click',async()=>{
  const btn=document.getElementById('saveAiSettingsBtn');btn.disabled=true;const old=btn.textContent;btn.textContent='적용 중...';
  try{const key=geminiApiKeyInput.value.trim();const res=await fetch('/api/system/ai_settings',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({api_key:key||null,model:geminiModelSelect.value.trim(),persist:persistApiKeyInput.checked})});const data=await res.json();if(!res.ok||!data.ok)throw new Error(data.message||'AI 설정 실패');renderAiSettings({editable:true,ai:data.ai});const modelData=await loadAvailableAiModels({silent:false,useTypedKey:false});if(!modelData)setAiStatusBox(data.message||'AI 설정을 적용했습니다.','ok');}
  catch(e){setAiStatusBox(e.message||String(e),'warn');}
  finally{geminiApiKeyInput.value='';btn.disabled=!aiSettingsEditable;btn.textContent=old;}
});
refreshAiModelsBtn?.addEventListener('click',()=>loadAvailableAiModels({silent:false,useTypedKey:true}));
document.getElementById('testAiBtn')?.addEventListener('click',async()=>{const btn=document.getElementById('testAiBtn');btn.disabled=true;const old=btn.textContent;btn.textContent='연결 중...';setAiStatusBox('Gemini 연결과 사용 모델을 확인하는 중입니다.','warn');try{if(aiSettingsEditable&&(geminiApiKeyInput.value.trim()||geminiModelSelect.value!==currentAiModel)){const key=geminiApiKeyInput.value.trim();const saveRes=await fetch('/api/system/ai_settings',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({api_key:key||null,model:geminiModelSelect.value.trim(),persist:persistApiKeyInput.checked})});const saveData=await saveRes.json();if(!saveRes.ok||!saveData.ok)throw new Error(saveData.message||'AI 설정 실패');currentAiModel=(saveData.ai||{}).model||geminiModelSelect.value;geminiApiKeyInput.value='';}const res=await fetch('/api/system/ai_test',{method:'POST'});const data=await res.json();if(!res.ok||!data.ok)throw new Error(data.message||'연결 실패');currentAiModel=data.model||currentAiModel;setModelOptions(data.models||availableAiModels,currentAiModel);setAiStatusBox(`● ${data.message} · 현재 사용 모델 ${currentAiModel}`,'ok');}catch(e){setAiStatusBox(e.message||String(e),'warn');}finally{btn.disabled=false;btn.textContent=old;}});
document.getElementById('clearAiKeyBtn')?.addEventListener('click',async()=>{if(!confirm('현재 입력 및 이 PC에 저장된 Gemini API 키를 삭제할까요?'))return;try{const res=await fetch('/api/system/ai_settings',{method:'DELETE'});const data=await res.json();if(!res.ok||!data.ok)throw new Error(data.message||'삭제 실패');renderAiSettings({editable:true,ai:data.ai});}catch(e){setAiStatusBox(e.message||String(e),'warn');}});
async function copyCurrentStudentUrl(){const text=document.getElementById('studentJoinUrl')?.textContent||'';try{await navigator.clipboard.writeText(text);alert('학생 접속 주소를 복사했습니다.');}catch(e){prompt('아래 주소를 복사하세요.',text);}}
document.getElementById('copyStudentUrlBtn')?.addEventListener('click',copyCurrentStudentUrl);
document.getElementById('settingsCopyStudentUrlBtn')?.addEventListener('click',copyCurrentStudentUrl);

function connectTeacherSocket(){
  if(teacherWs){try{teacherWs.close();}catch(e){}}
  const wsUrl=new URL('/ws/teacher', location.href);
  wsUrl.protocol=location.protocol==='https:'?'wss:':'ws:';
  if(teacherRoomCode)wsUrl.searchParams.set('room',teacherRoomCode);
  const ws=new WebSocket(wsUrl.href);
  teacherWs=ws;
  ws.onmessage=(ev)=>{
  const msg=JSON.parse(ev.data);
  if(msg.type==='game_end'){lastGameEndPayload=msg;updateCeremonyButton('finished');return;}
  if(msg.type==='positions'){
    if(!currentState)return;
    const updates=new Map((msg.players||[]).map(p=>[String(p.id||''),p]));
    currentState.players=(currentState.players||[]).map(p=>Object.assign(p,updates.get(String(p.id||''))||{}));
    if(Number.isFinite(Number(msg.remaining_time))){currentState.remaining_time=Number(msg.remaining_time);document.getElementById('remainValue').textContent=fmt(currentState.remaining_time);}
    scheduleTeacherMapRender(currentState);
    return;
  }
  if(msg.type!=='state')return;
  currentState=msg;
  updateScreen(msg);
  const room=msg.room||{};
  const settings=msg.settings||{};
  const players=msg.players||[];
  const participants=msg.participants||[];
  const rankings=msg.rankings||[];
  const teamRankings=msg.team_rankings||[];
  const battles=msg.battles||[];
  const logs=msg.logs||[];
  const teamMode=room.game_mode==='team';
  statusBar.textContent=`[현재상황: ${statusText(msg.game_status)}]`;applyStatusStyle(msg.game_status);updateCeremonyButton(msg.game_status);syncTeacherMusic(msg.game_status);
  roomTitleBar.textContent='REMAP';
  document.getElementById('codeValue').textContent=room.code||'----';
  refreshAccessInfo(room.code||'');
  setStat('stateValue',statusText(msg.game_status));
  setStat('playerCountValue',(participants.length||0)+'명');
  document.getElementById('remainValue').textContent=fmt(msg.remaining_time);
  setStat('teamCountValue',(msg.team_counts&&msg.team_counts.length?msg.team_counts.map(t=>`${t.team}:${Number(t.count||0)}`).join(' / '):'-'));
  setStat('unsubmittedValue',(Number(msg.unsubmitted_count||0))+'명');
  roomBox.innerHTML=`<div class='item'><span>방 제목</span><strong>${escapeHtml(room.title||'-')}</strong></div><div class='item'><span>방장</span><strong>${escapeHtml(room.owner||settings.teacher_owner||'-')}</strong></div><div class='item'><span>방 코드</span><strong>${escapeHtml(room.code||'-')}</strong></div><div class='item'><span>게임 모드</span><strong>${teamMode?'팀전':'개인전'}</strong></div>${teamMode?`<div class='item'><span>팀 수</span><strong>${Number(room.team_count||0)||'-'}</strong></div>`:''}<div class='item'><span>맵 종류</span><strong>${escapeHtml(room.map_label||'-')}</strong></div><div class='item'><span>보물상자</span><strong>${settings.treasure_enabled?'ON':'OFF'}</strong></div><div class='item'><span>배틀 문제 수</span><strong>${Number(settings.question_count||0)}</strong></div><div class='item'><span>제한시간</span><strong>${Number(settings.question_time_limit||0)}초</strong></div><div class='item'><span>점수</span><strong>${Number(settings.score_win||0)}/${Number(settings.score_draw||0)}/${Number(settings.score_lose||0)}</strong></div>`;
  renderRoster(participants);
  rankingBox.innerHTML=rankings.length?rankings.map(r=>`<div class='item'><span>${Number(r.rank)||'-'}. ${escapeHtml(r.nickname)}${teamMode&&r.team?` (${escapeHtml(r.team)})`:''}</span><strong>${Number(r.score||0)}</strong></div>`).join(''):'<div class="mini">순위 없음</div>';
  teamRankingBox.innerHTML=teamMode?(teamRankings.length?teamRankings.map(r=>`<div class='item'><span>${Number(r.rank)||'-'}. ${escapeHtml(r.team)}팀</span><strong>${Number(r.score||0)}</strong></div>`).join(''):'<div class="mini">팀 순위 없음</div>'):'<div class="mini">개인전 모드</div>';
  battleBox.innerHTML=battles.length?battles.map(b=>`<div class='item'><span>${(b.players||[]).map(escapeHtml).join(' vs ')}</span><strong>${Number(b.progress||0)}/${Number(b.total||0)}</strong></div>`).join(''):'<div class="empty">진행 중인 배틀 없음</div>';if(treasureSummaryBox){const treasures=msg.treasure_summary||[];treasureSummaryBox.innerHTML=treasures.length?treasures.map(t=>`<div class='treasureSummaryItem'><span>${Number(t.index)||'-'}번 · ${Number(t.score||0)}점<br><span class='mini'>정답 ${Number(t.correct_count||0)}명</span></span><strong>${Number(t.solved_count||0)}/${Number(t.player_count||0)}명 풀이</strong></div>`).join(''):'<div class="mini">보물상자 모드 OFF</div>';};
  logBox.innerHTML=logs.length?logs.slice().reverse().map(l=>`<div class='item'><span>${escapeHtml(l.time)}</span><span>${escapeHtml(l.message)}</span></div>`).join(''):'<div class="mini">로그 없음</div>';
  renderAiReviews(msg.ai_reviews||[], msg.ai_review_meta||{});
  ids.forEach(id=>{const el=document.getElementById(id);if(el&&settings[id]!==undefined&&!editingRoom)el.value=settings[id];});
  syncModeUI();
  syncMapUI();
  resizeCanvas(settings);
  scheduleTeacherMapRender(msg);
  if(room.code && room.code!==teacherRoomCode){setTeacherRoomCode(room.code);}
};
  ws.onclose=()=>{if(teacherWs===ws){teacherWs=null;}};
}
document.getElementById('createBtn').onclick=async()=>{
  const btn=document.getElementById('createBtn');
  btn.disabled=true;btn.textContent='방 생성 중...';
  const payload={};
  ids.forEach(id=>{const el=document.getElementById(id);payload[id]=(id==='room_title'||id==='teacher_owner'||id==='game_mode'||id==='map_type')?el.value:Number(el.value);});
  payload.treasure_enabled=!!treasureEnabledInput?.checked;
  payload.treasure_count=payload.treasure_enabled?Math.max(1,Math.min(12,Number(treasureCountInput?.value||1))):0;
  payload.treasure_questions=collectTreasureQuestions();
  if(payload.treasure_enabled){
    if(payload.treasure_questions.length!==payload.treasure_count || !validateTreasureQuestions(payload.treasure_questions)){
      alert(`보물상자 문제 ON 상태에서는 보물 문제 ${payload.treasure_count}개를 모두 입력해야 합니다. 문제, 4개 선택지, 정답, 점수를 확인해주세요.`);
      btn.disabled=false;btn.textContent='방 생성';return;
    }
  }
  payload.background_data_url=bgDataUrl||null;
  editingRoom=false;
  try{
    const res=await fetch('/api/teacher/create_room',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
    const data=await res.json().catch(()=>({ok:false,message:'방 생성 실패'}));
    if(res.ok&&data.ok){
      if(data.room_code){setTeacherRoomCode(data.room_code);connectTeacherSocket();}
      showOperate();syncTeacherMusic('lobby',true);
    }else{
      alert(data.message||'방 생성 실패');editingRoom=true;showCreate();
    }
  }catch(e){
    alert('방 생성 중 연결 오류가 발생했습니다. 다시 시도해주세요.');editingRoom=true;showCreate();
  }finally{
    btn.disabled=false;btn.textContent='방 생성';
  }
};
document.getElementById('startBtn').onclick=()=>{syncTeacherMusic('running',true);return fetch(teacherApi('/api/teacher/start'),{method:'POST'});};
document.getElementById('endBtn').onclick=()=>{syncTeacherMusic('finished',true);return fetch(teacherApi('/api/teacher/end'),{method:'POST'});};
document.getElementById('resetBtn').onclick=()=>{syncTeacherMusic('lobby',true);return fetch(teacherApi('/api/teacher/reset'),{method:'POST'});};
document.getElementById('exportQuestionsBtn').onclick=()=>{window.location.href=teacherApi('/api/teacher/export_questions.xlsx');};
document.getElementById('aiReviewBtn').onclick=async()=>{const btn=document.getElementById('aiReviewBtn');btn.disabled=true;const old=btn.textContent;btn.textContent='AI 검토 중...';if(aiReviewBox){aiReviewBox.innerHTML='<div class="mini">AI가 학생 문제를 보수적으로 검토하는 중입니다. 무료 API 환경에서는 잠시 걸릴 수 있습니다.</div>';}try{const res=await fetch(teacherApi('/api/teacher/ai_review'),{method:'POST'});const data=await res.json().catch(()=>({ok:false,message:'응답 해석 실패',items:[]}));if(data.ok){renderAiReviews(data.items||[],data.meta||{});}else if(aiReviewBox){aiReviewBox.innerHTML=`<div class="mini">${escapeHtml(data.message||'AI 검토를 실행하지 못했습니다.')}</div>`;}}catch(e){if(aiReviewBox){aiReviewBox.innerHTML=`<div class="mini">AI 검토 연결 오류: ${escapeHtml(e.message||e)}</div>`;}}finally{btn.disabled=false;btn.textContent=old;}};
document.getElementById('newRoomBtn').onclick=async()=>{const btn=document.getElementById('newRoomBtn');btn.disabled=true;try{if(currentState&&['countdown','running'].includes(currentState.game_status)){await fetch(teacherApi('/api/teacher/end'),{method:'POST'});}else{await fetch(teacherApi('/api/teacher/new_room_setup'),{method:'POST'});}}catch(e){console.error(e);}finally{stopTeacherMusic();setTeacherRoomCode('');connectTeacherSocket();btn.disabled=false;showCreate();}};
document.getElementById('clearBgLiveBtn').onclick=()=>fetch(teacherApi('/api/teacher/clear_background'),{method:'POST'});

connectTeacherSocket();
function resizeCanvas(settings){const w=Number(settings.map_width)||1060;const h=Number(settings.map_height)||612;if(canvas.width!==w)canvas.width=w;if(canvas.height!==h)canvas.height=h;document.documentElement.style.setProperty('--map-aspect',String(w/h));if(settings.background_data_url){if(!bgImage||bgImage.src!==settings.background_data_url){const img=new Image();img.onload=()=>currentState&&scheduleTeacherMapRender(currentState);img.src=settings.background_data_url;bgImage=img;}}else{bgImage=null;}}
function buildTeacherEndPayload(){const msg=currentState||{};const players=(msg.players||[]).slice().sort((a,b)=>(Number(b.score||0)-Number(a.score||0))||(Number(b.correct_count||0)-Number(a.correct_count||0))||String(a.nickname||'').localeCompare(String(b.nickname||'')));const best=players.slice().sort((a,b)=>(Number(b.correct_count||0)-Number(a.correct_count||0))||(Number(a.answer_count||0)-Number(b.answer_count||0))||String(a.nickname||'').localeCompare(String(b.nickname||'')))[0]||null;const most=players.slice().sort((a,b)=>(Number(b.battles_played||0)-Number(a.battles_played||0))||(Number(b.correct_count||0)-Number(a.correct_count||0))||String(a.nickname||'').localeCompare(String(b.nickname||'')))[0]||null;return {rankings:msg.rankings||players.map((p,i)=>({...p,rank:i+1})),team_rankings:msg.team_rankings||[],logs:msg.student_logs||msg.logs||[],player_stats:players.map(p=>({nickname:p.nickname,team:p.team,score:p.score,correct_count:p.correct_count,answer_count:p.answer_count,battles_played:p.battles_played,color:p.color})),best_correct:best?{nickname:best.nickname,correct_count:best.correct_count}:null,most_battles:most?{nickname:most.nickname,battles_played:most.battles_played}:null,winner_team:(msg.team_rankings&&msg.team_rankings[0])||null};}
let teacherCeremonyWindow=null;
function openTeacherCeremony(){
  const baseUrl=teacherApi('/teacher/ceremony');
  const url=baseUrl+(baseUrl.includes('?')?'&':'?')+'_round='+Date.now();
  try{
    if(teacherCeremonyWindow&&!teacherCeremonyWindow.closed){
      teacherCeremonyWindow.location.href=url;
      teacherCeremonyWindow.focus();
      return;
    }
  }catch(e){}
  teacherCeremonyWindow=window.open(url,'remap_teacher_ceremony','width=1280,height=900');
  if(teacherCeremonyWindow){try{teacherCeremonyWindow.focus();}catch(e){}}
}
const ceremonyBtnEl=document.getElementById('ceremonyBtn');
if(ceremonyBtnEl){ceremonyBtnEl.onclick=openTeacherCeremony;}

/* ===== v3.37 teacher monitoring smooth render patch =====
   교사 화면은 서버 수신 주기와 별도로 requestAnimationFrame으로 부드럽게 보간합니다.
   서버 메시지 빈도를 다시 높이지 않고도 학생 캐릭터가 끊겨 보이는 느낌을 줄입니다. */
let teacherMapMsg=null;
let teacherRenderLoopOn=false;
let teacherLastFrameTime=0;
const teacherPlayerDisplay=new Map();
function copyTeacherMsgForDraw(msg){
  if(!msg)return null;
  const cloned=Object.assign({}, msg);
  cloned.players=(msg.players||[]).map(p=>Object.assign({}, p));
  cloned.map_walls=msg.map_walls||[];
  return cloned;
}
function updateTeacherSmoothTargets(msg){
  const now=performance.now();
  const alive=new Set();
  (msg.players||[]).forEach(p=>{
    const id=String(p.id||p.nickname||'');
    if(!id)return;
    alive.add(id);
    let d=teacherPlayerDisplay.get(id);
    const tx=Number(p.x)||0, ty=Number(p.y)||0;
    if(!d){
      d={x:tx,y:ty,targetX:tx,targetY:ty,lastSeen:now,raw:p};
      teacherPlayerDisplay.set(id,d);
    }else{
      const jump=Math.hypot(tx-d.x, ty-d.y);
      d.targetX=tx;d.targetY=ty;d.lastSeen=now;d.raw=p;
      if(jump>220 || !Number.isFinite(jump)){d.x=tx;d.y=ty;}
    }
  });
  for(const [id,d] of teacherPlayerDisplay.entries()){
    if(!alive.has(id) || now-d.lastSeen>4000){teacherPlayerDisplay.delete(id);}
  }
}
function scheduleTeacherMapRender(msg){
  teacherMapMsg=msg;
  updateTeacherSmoothTargets(msg);
  if(!teacherRenderLoopOn){
    teacherRenderLoopOn=true;
    teacherLastFrameTime=performance.now();
    requestAnimationFrame(teacherSmoothRenderFrame);
  }
}
function teacherSmoothRenderFrame(now){
  if(!teacherMapMsg){teacherRenderLoopOn=false;return;}
  const dt=Math.min(50, Math.max(0, now-teacherLastFrameTime || 16));
  teacherLastFrameTime=now;
  const alpha=1-Math.pow(0.001, dt/180); // 약 0.18초 안에 목표 지점으로 자연스럽게 접근
  for(const d of teacherPlayerDisplay.values()){
    d.x += (d.targetX-d.x)*alpha;
    d.y += (d.targetY-d.y)*alpha;
  }
  const drawMsg=copyTeacherMsgForDraw(teacherMapMsg);
  if(drawMsg){
    drawMsg.players=(teacherMapMsg.players||[]).map(p=>{
      const id=String(p.id||p.nickname||'');
      const d=teacherPlayerDisplay.get(id);
      return d?Object.assign({},p,{x:d.x,y:d.y}):p;
    });
    renderMap(drawMsg);
  }
  const visible=operateScreen&&operateScreen.style.display!=='none';
  if(visible && teacherMapMsg && ['running','countdown','lobby'].includes((currentState&&currentState.game_status)||'lobby')){
    requestAnimationFrame(teacherSmoothRenderFrame);
  }else{
    teacherRenderLoopOn=false;
  }
}

function renderMap(msg){
  const teamMode=!!(currentState&&currentState.room&&currentState.room.game_mode==='team');
  RemapWorld.paintScene(ctx,{
    width:canvas.width,height:canvas.height,
    bgImage:bgImage,
    walls:msg.map_walls||[],
    chests:msg.treasure_chests||[],
    solvedIds:{has:function(){return false;}},
    battles:msg.battles||[],
    players:msg.players||[],
    time:(performance.now?performance.now():Date.now()),
    playerOptions:function(p){
      const bodyColor=p.color||'#3f8fe0';
      return {bodyColor:bodyColor,mascot:getPlayerMascot(bodyColor),
              teamLabel:(teamMode&&p.team)?(' ['+p.team+']'):''};
    }
  });
}
function hexToRgb(hex){const clean=(hex||'#3f8fe0').replace('#','');const normalized=clean.length===3?clean.split('').map(c=>c+c).join(''):clean;const n=parseInt(normalized,16);return {r:(n>>16)&255,g:(n>>8)&255,b:n&255};}function darkenColor(hex,factor=0.22){const {r,g,b}=hexToRgb(hex);return `rgb(${Math.max(0,Math.floor(r*(1-factor)))},${Math.max(0,Math.floor(g*(1-factor)))},${Math.max(0,Math.floor(b*(1-factor)))})`;}function lightenColor(hex,factor=0.18){const {r,g,b}=hexToRgb(hex);return `rgb(${Math.min(255,Math.floor(r+(255-r)*factor))},${Math.min(255,Math.floor(g+(255-g)*factor))},${Math.min(255,Math.floor(b+(255-b)*factor))})`;}function alphaColor(hex,alpha){const {r,g,b}=hexToRgb(hex);return `rgba(${r},${g},${b},${alpha})`;}
function normalizeCharacterColor(color){const raw=String(color||'').trim();const cleaned=raw.replace(/[^0-9a-fA-F]/g,'');if(cleaned.length===3){return cleaned.split('').map(ch=>ch+ch).join('').toLowerCase();}if(cleaned.length>=6){return cleaned.slice(0,6).toLowerCase();}return '3f8fe0';}
function buildCharacterSvgUrl(color){return `/character/${normalizeCharacterColor(color)}.svg`; }
const playerMascotCache={};
function getPlayerMascot(color){const key=normalizeCharacterColor(color);if(!playerMascotCache[key]){const img=new Image();img.onload=()=>{if(currentState)scheduleTeacherMapRender(currentState);};img.onerror=()=>{playerMascotCache[key]=null;};img.src=buildCharacterSvgUrl(key);playerMascotCache[key]=img;}return playerMascotCache[key];}

function roundRect(x,y,w,h,r,fill,stroke){ctx.beginPath();ctx.moveTo(x+r,y);ctx.arcTo(x+w,y,x+w,y+h,r);ctx.arcTo(x+w,y+h,x,y+h,r);ctx.arcTo(x,y+h,x,y,r);ctx.arcTo(x,y,x+w,y,r);ctx.closePath();if(fill)ctx.fill();if(stroke)ctx.stroke()}
showCreate();
</script>
</body>
</html>
"""
# ---------------------------------------------------------------------------
# Compose the pages: the design system (tokens, animations, base, components)
# plus one screen stylesheet each.  Everything is inlined, so no screen needs
# a CDN or an extra request and the server keeps working offline.
# ---------------------------------------------------------------------------

def _compose(html: str, screen_css: str, *, world_js: bool = True) -> str:
    html = html.replace('__REMAP_CSS__', shared_css() + screen_css)
    html = html.replace('__RM_SPRITE__', ICON_SPRITE)
    html = html.replace('__RM_WORLD__', WORLD_BACKDROP)
    html = html.replace('__RM_WORLD_JS__', WORLD_CANVAS_JS if world_js else '')
    return html

STUDENT_HTML = STUDENT_HTML.replace('__CHAR_COLORS__', json.dumps(CHAR_COLORS))
STUDENT_HTML = _compose(STUDENT_HTML, STUDENT_CSS)
TEACHER_HTML = _compose(TEACHER_HTML, TEACHER_CSS)
TEACHER_CEREMONY_HTML = _compose(TEACHER_CEREMONY_HTML, CEREMONY_CSS, world_js=False)
