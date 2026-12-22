"""
app.py — Interface Streamlit do SEQUENCE (Local + Multiplayer Online em Memória).

Camada visual e de rede: toda regra do jogo permanece em game_logic.py.
No modo online, a instância `Game` vive dentro de `@st.cache_resource`,
permitindo partidas entre dois dispositivos sem banco de dados externo.
"""
import random
import string
import time
from typing import Any, Dict, Optional

import streamlit as st

from game_logic import (
    BOARD,
    CORNERS,
    SEQUENCES_TO_WIN,
    SIZE,
    Game,
    card_text,
    is_one_eyed,
    is_two_eyed,
)

st.set_page_config(page_title="Sequence", page_icon="🃏", layout="wide")

CHIP = {0: "🟡", 1: "🔵"}  # ficha normal (Amarelo vs Azul)
LOCKED_CHIP = {0: "🟨", 1: "🟦"}  # ficha travada em sequência completa

# Mantém a grade 10x10 compacta, centralizada e com letras grandes (otimizado para 100% de zoom).
st.markdown(
    """
    <style>
    /* Reduz a largura total para deixar os botões mais estreitos/compactos */
    .st-key-board {
        max-width: 560px !important;
        margin: 0 auto !important;
    }

    .st-key-hand {
        max-width: 640px !important;
        margin: 0 auto !important;
    }

    .st-key-board div[data-testid="stHorizontalBlock"],
    .st-key-hand div[data-testid="stHorizontalBlock"] {
        flex-wrap: nowrap !important;
        gap: 0.2rem !important;
        justify-content: center !important;
    }

    .st-key-board div[data-testid="stColumn"],
    .st-key-hand div[data-testid="stColumn"] {
        min-width: 0 !important;
        flex: 1 1 0 !important;
    }

    /* Botões do tabuleiro: menores e mais justos em volta da carta */
    .st-key-board button,
    .st-key-board button[data-testid="stBaseButton-secondary"],
    .st-key-board button[data-testid="stBaseButton-primary"] {
        padding: 0 !important;
        min-height: 2.3rem !important;
        height: 2.3rem !important;
        line-height: 1 !important;
    }

    /* Força o número e o naipe a preencherem melhor o botão */
    .st-key-board button div,
    .st-key-board button p,
    .st-key-board button span,
    .st-key-board [data-testid="stMarkdownContainer"] p {
        font-size: 1.4rem !important;
        font-weight: 800 !important;
        margin: 0 !important;
        padding: 0 !important;
        line-height: 1 !important;
    }

    .st-key-board .stButton {
        margin-bottom: -0.65rem !important;
    }

    /* Botões da mão do jogador */
    .st-key-hand button {
        min-height: 2.8rem !important;
        padding: 0.1rem 0.2rem !important;
    }

    .st-key-hand button div,
    .st-key-hand button p,
    .st-key-hand button span,
    .st-key-hand [data-testid="stMarkdownContainer"] p {
        font-size: 1.45rem !important;
        font-weight: 800 !important;
        margin: 0 !important;
        line-height: 1 !important;
    }

    .room-code {
        font-size: 2rem; font-weight: 800; letter-spacing: 6px;
        padding: 0.4rem 1.2rem; border-radius: 10px;
        background: rgba(56, 189, 248, 0.15); border: 2px dashed #38BDF8;
        display: inline-block; margin: 0.3rem 0;
    }
    </style>
    """,
    unsafe_allow_html=True,
)
# --------------------------------------------------------------------------- #
# Gerenciador de Salas em Memória (Sem Serviço Externo)
# --------------------------------------------------------------------------- #
@st.cache_resource
def get_room_manager() -> Dict[str, Dict[str, Any]]:
    """Repositório em memória compartilhado entre todas as sessões da instância."""
    return {}


def cleanup_old_rooms(ttl_seconds: int = 3600) -> None:
    """Remove salas inativas há mais de 1 hora para liberar memória."""
    rooms = get_room_manager()
    now = time.time()
    expired = [code for code, r in rooms.items() if now - r["updated_at"] > ttl_seconds]
    for code in expired:
        del rooms[code]


def generate_room_code(length: int = 4) -> str:
    rooms = get_room_manager()
    alphabet = string.ascii_uppercase + string.digits
    while True:
        code = "".join(random.choices(alphabet, k=length))
        if code not in rooms:
            return code


def create_online_room(host_name: str, custom_code: Optional[str] = None) -> str:
    cleanup_old_rooms()
    rooms = get_room_manager()
    code = custom_code.strip().upper() if custom_code else generate_room_code()

    if code in rooms:
        return code

    game = Game(vs_cpu=False)
    game.names = [host_name.strip() or "Jogador 1", "Aguardando..."]

    rooms[code] = {
        "code": code,
        "game": game,
        "players": {0: host_name.strip() or "Jogador 1", 1: None},
        "status": "waiting",  # waiting | playing
        "version": 0,
        "updated_at": time.time(),
    }
    return code


def join_online_room(code: str, guest_name: str) -> tuple[bool, str]:
    rooms = get_room_manager()
    code = code.strip().upper()

    if code not in rooms:
        return False, "Sala não encontrada. Verifique o código."

    room = rooms[code]
    if room["players"][1] is not None:
        return False, "Esta sala já está lotada (2/2 jogadores)."

    clean_name = guest_name.strip() or "Jogador 2"
    room["players"][1] = clean_name
    room["game"].names[1] = clean_name
    room["status"] = "playing"
    room["version"] += 1
    room["updated_at"] = time.time()
    return True, "Conectado à sala!"


def reset_online_room(code: str) -> None:
    rooms = get_room_manager()
    if code in rooms:
        room = rooms[code]
        new_g = Game(vs_cpu=False)
        new_g.names = [room["players"][0] or "Jogador 1", room["players"][1] or "Jogador 2"]
        room["game"] = new_g
        room["version"] += 1
        room["updated_at"] = time.time()


def leave_online_room() -> None:
    code = st.session_state.get("online_room")
    p_idx = st.session_state.get("online_player")
    rooms = get_room_manager()

    if code and code in rooms:
        if p_idx == 0:
            del rooms[code]  # Anfitrião saiu -> encerra sala
        elif p_idx == 1:
            rooms[code]["players"][1] = None
            rooms[code]["game"].names[1] = "Aguardando..."
            rooms[code]["status"] = "waiting"
            rooms[code]["version"] += 1
            rooms[code]["updated_at"] = time.time()

    st.session_state.online_room = None
    st.session_state.online_player = None
    st.session_state.selected = None
    st.session_state.celebrated = False
    # --------------------------------------------------------------------------- #
# Inicialização de Estado e Suporte a Parâmetros de URL (Portal)
# --------------------------------------------------------------------------- #
def new_local_game(vs_cpu: bool) -> None:
    st.session_state.app_mode = "local"
    st.session_state.online_room = None
    st.session_state.online_player = None
    st.session_state.game = Game(vs_cpu=vs_cpu)
    st.session_state.selected = None
    st.session_state.hidden = not vs_cpu
    st.session_state.celebrated = False


if "app_mode" not in st.session_state:
    new_local_game(vs_cpu=True)

# Permite entrar direto via link do Fliperama (?sala=ABCD&jogador=1)
params = st.query_params
if "sala" in params and "jogador" in params and st.session_state.get("online_room") is None:
    url_code = str(params["sala"]).strip().upper()
    url_player = 0 if str(params["jogador"]) == "1" else 1
    rooms = get_room_manager()
    if url_player == 0:
        create_online_room("Jogador 1", custom_code=url_code)
        st.session_state.app_mode = "online"
        st.session_state.online_room = url_code
        st.session_state.online_player = 0
    elif url_code in rooms:
        join_online_room(url_code, "Jogador 2")
        st.session_state.app_mode = "online"
        st.session_state.online_room = url_code
        st.session_state.online_player = 1


def get_active_game() -> Optional[Game]:
    if st.session_state.app_mode == "online":
        code = st.session_state.get("online_room")
        rooms = get_room_manager()
        if code and code in rooms:
            return rooms[code]["game"]
        return None
    return st.session_state.game


def touch_room() -> None:
    """Atualiza timestamp e versão da sala após uma jogada online."""
    if st.session_state.app_mode == "online":
        code = st.session_state.get("online_room")
        rooms = get_room_manager()
        if code and code in rooms:
            rooms[code]["version"] += 1
            rooms[code]["updated_at"] = time.time()


# --------------------------------------------------------------------------- #
# Callbacks de Jogada (Local & Online)
# --------------------------------------------------------------------------- #
def _after_turn(gg: Game) -> None:
    st.session_state.selected = None
    if st.session_state.app_mode == "local":
        if not gg.vs_cpu and gg.winner is None:
            st.session_state.hidden = True
    else:
        touch_room()


def select_card(i: int) -> None:
    st.session_state.selected = None if st.session_state.selected == i else i


def on_cell(r: int, c: int) -> None:
    gg = get_active_game()
    if gg is None:
        return

    # Validação extra no modo online para evitar jogadas fora de turno
    if st.session_state.app_mode == "online" and gg.current != st.session_state.online_player:
        st.toast("Aguarde a vez do oponente!", icon="⏳")
        return

    sel = st.session_state.selected
    if sel is None:
        st.toast("Selecione primeiro uma carta da sua mão.", icon="⚠️")
        return

    ok, msg = gg.play(gg.current, sel, (r, c))
    if not ok:
        st.toast(msg, icon="⚠️")
        return
    st.toast(msg, icon="✅")
    _after_turn(gg)


def on_exchange() -> None:
    gg = get_active_game()
    if gg is None:
        return
    if st.session_state.app_mode == "online" and gg.current != st.session_state.online_player:
        return

    ok, msg = gg.exchange_dead(gg.current, st.session_state.selected)
    st.toast(msg, icon="♻️" if ok else "⚠️")
    if ok:
        st.session_state.selected = None
        touch_room()


def on_pass() -> None:
    gg = get_active_game()
    if gg is None:
        return
    if st.session_state.app_mode == "online" and gg.current != st.session_state.online_player:
        return

    ok, msg = gg.pass_turn(gg.current)
    st.toast(msg, icon="⏭️" if ok else "⚠️")
    if ok:
        _after_turn(gg)


def on_reveal() -> None:
    st.session_state.hidden = False
    # --------------------------------------------------------------------------- #
# Componentes Visuais
# --------------------------------------------------------------------------- #
def card_label(card) -> str:
    text = card_text(card)
    if card[1] == "♥":
        return f":orange[{text}]"
    if card[1] == "♦":
        return f":blue[{text}]"
    return text


def render_hand(gg: Game, player_idx: int, selected: Optional[int], interactive: bool) -> None:
    hand = gg.hands[player_idx]
    with st.container(key="hand"):
        cols = st.columns(max(len(hand), 1))
        for i, card in enumerate(hand):
            label = card_label(card)
            if is_two_eyed(card):
                label += " 👁️👁️"
            elif is_one_eyed(card):
                label += " 👁️"
            if gg.is_dead(card, player_idx):
                label += " 💀"
            cols[i].button(
                label,
                key=f"hand_{player_idx}_{i}",
                on_click=select_card,
                args=(i,),
                disabled=not interactive,
                type="primary" if selected == i else "secondary",
                use_container_width=True,
            )


def render_board(gg: Game, interactive: bool, targets: set) -> None:
    locked = [gg.locked_cells(0), gg.locked_cells(1)]
    with st.container(key="board"):
        for r in range(SIZE):
            cols = st.columns(SIZE)
            for c in range(SIZE):
                owner = gg.board[r][c]
                if (r, c) in CORNERS:
                    cols[c].button("⭐", key=f"cell_{r}_{c}", disabled=True, use_container_width=True)
                    continue
                if owner is not None:
                    label = (LOCKED_CHIP if (r, c) in locked[owner] else CHIP)[owner]
                else:
                    label = card_label(BOARD[r][c])
                cols[c].button(
                    label,
                    key=f"cell_{r}_{c}",
                    on_click=on_cell,
                    args=(r, c),
                    disabled=not interactive,
                    type="primary" if (r, c) in targets else "secondary",
                    use_container_width=True,
                    help=f"Linha {r + 1}, coluna {c + 1}",
                )


def render_lobby() -> None:
    """Tela de criação e entrada em salas online."""
    st.subheader("🌐 Lobby Multiplayer Online (2 Jogadores)")
    st.caption("Jogue com um amigo em outro navegador ou celular sem precisar criar conta.")

    col1, col2 = st.columns(2, gap="large")

    with col1:
        with st.container(border=True):
            st.markdown("### 🎮 Criar Nova Sala")
            host_name = st.text_input("Seu nome (Jogador 1 🟡)", value="Jogador 1", key="lobby_host_name")
            if st.button("Gerar Sala Online", type="primary", use_container_width=True):
                code = create_online_room(host_name)
                st.session_state.online_room = code
                st.session_state.online_player = 0
                st.session_state.selected = None
                st.session_state.celebrated = False
                st.rerun()

    with col2:
        with st.container(border=True):
            st.markdown("### 🔑 Entrar em uma Sala")
            guest_name = st.text_input("Seu nome (Jogador 2 🔵)", value="Jogador 2", key="lobby_guest_name")
            room_code = st.text_input("Código da Sala (4 letras/números)", max_chars=4, placeholder="Ex: K9P2").upper()
            if st.button("Conectar na Sala", use_container_width=True):
                if len(room_code.strip()) != 4:
                    st.error("Digite o código de 4 caracteres da sala.")
                else:
                    ok, msg = join_online_room(room_code, guest_name)
                    if ok:
                        st.session_state.online_room = room_code.strip().upper()
                        st.session_state.online_player = 1
                        st.session_state.selected = None
                        st.session_state.celebrated = False
                        st.rerun()
                    else:
                        st.error(msg)
                        # --------------------------------------------------------------------------- #
# Sidebar
# --------------------------------------------------------------------------- #
with st.sidebar:
    st.header("🃏 Sequence")

    options = [
        "1 jogador vs CPU",
        "2 jogadores (mesmo dispositivo)",
        "2 jogadores online (Lobby)",
    ]
    if st.session_state.app_mode == "online":
        default_idx = 2
    elif st.session_state.game.vs_cpu:
        default_idx = 0
    else:
        default_idx = 1

    mode = st.radio("Modo de jogo", options, index=default_idx)

    if mode == "2 jogadores online (Lobby)":
        if st.session_state.app_mode != "online":
            st.session_state.app_mode = "online"
            st.session_state.online_room = None
            st.session_state.online_player = None
            st.rerun()

        if st.session_state.get("online_room"):
            st.info(f"Sala ativa: **{st.session_state.online_room}**")
            if st.session_state.online_player == 0:
                if st.button("🔄 Reiniciar Partida na Sala", use_container_width=True):
                    reset_online_room(st.session_state.online_room)
                    st.session_state.selected = None
                    st.session_state.celebrated = False
                    st.rerun()
            if st.button("🚪 Sair da Sala", use_container_width=True):
                leave_online_room()
                st.rerun()
    else:
        if st.button("🔄 Novo jogo", use_container_width=True) or st.session_state.app_mode == "online":
            new_local_game(vs_cpu=mode.startswith("1"))
            st.rerun()

    with st.expander("📖 Regras rápidas"):
        st.markdown(
            """
- Jogue uma carta e coloque sua ficha numa casa livre equivalente; depois compre outra.
- **Objetivo:** 2 sequências de 5 fichas seguidas (linha, coluna ou diagonal). Duas sequências podem compartilhar 1 ficha.
- ⭐ **Cantos** valem como ficha de todos.
- **J♣ / J♦ (dois olhos 👁️👁️):** ficha em qualquer casa livre.
- **J♠ / J♥ (um olho 👁️):** remove ficha inimiga (exceto de sequências completas 🟨🟦).
- **Carta morta 💀:** as 2 casas estão ocupadas → troque por outra (1x por turno).
            """
        )

    active_g = get_active_game()
    if active_g:
        st.caption(f"Monte: {len(active_g.deck)} cartas")

# --------------------------------------------------------------------------- #
# Tela Principal
# --------------------------------------------------------------------------- #
st.title("🃏 SEQUENCE")

# Caso 1: Modo Online sem sala conectada -> Mostra Lobby
if st.session_state.app_mode == "online" and not st.session_state.get("online_room"):
    render_lobby()
    st.stop()


# Renderização da Partida (Local ou Online)
def render_match_arena() -> None:
    is_online = st.session_state.app_mode == "online"
    rooms = get_room_manager()
    room_code = st.session_state.get("online_room")

    # Valida se a sala online ainda existe
    if is_online:
        if not room_code or room_code not in rooms:
            st.warning("⚠️ A sala foi encerrada pelo anfitrião ou expirou.")
            if st.button("Voltar ao Lobby"):
                leave_online_room()
                st.rerun()
            return

        room = rooms[room_code]
        if room["status"] == "waiting":
            st.info("⏳ **Aguardando o Jogador 2 entrar na sala...**")
            st.markdown(f"Compartilhe este código: <div class='room-code'>{room_code}</div>", unsafe_allow_html=True)
            st.caption("A partida começará automaticamente assim que o segundo jogador conectar.")
            return

    g = get_active_game()
    if g is None:
        return

    # Define qual mão exibir e se é o turno deste usuário
    if is_online:
        my_idx = st.session_state.online_player
        is_my_turn = (g.winner is None) and (g.current == my_idx)
        interactive = is_my_turn
        hand_owner_idx = my_idx
        st.caption(f"🌐 Sala **{room_code}** · Você é **{CHIP[my_idx]} {g.names[my_idx]}**")
    else:
        my_idx = g.current
        is_my_turn = (g.winner is None) and (not g.vs_cpu or g.current == 0)
        interactive = is_my_turn and not st.session_state.hidden
        hand_owner_idx = g.current

    # Placar
    score_cols = st.columns(2)
    for p in (0, 1):
        with score_cols[p]:
            turno_tag = " 🟢 (Jogando)" if (g.winner is None and g.current == p) else ""
            st.metric(
                f"{CHIP[p]} {g.names[p]}{turno_tag}",
                f"{len(g.sequences[p])} / {SEQUENCES_TO_WIN} sequências",
            )

    selected = st.session_state.selected
    if selected is not None and (g.winner is not None or selected >= len(g.hands[hand_owner_idx])):
        selected = st.session_state.selected = None

    targets: set = set()

    # Mensagens de status e exibição da mão
    if g.winner is not None:
        if g.winner == -1:
            st.warning("🤝 Empate! Ninguém consegue mais jogar.")
        else:
            st.success(f"🏆 {CHIP[g.winner]} {g.names[g.winner]} venceu a partida!")
            if not st.session_state.celebrated:
                st.balloons()
                st.session_state.celebrated = True
    elif not is_online and st.session_state.hidden:
        st.info(f"🔒 Vez de {CHIP[g.current]} **{g.names[g.current]}**. Passe o dispositivo e clique abaixo para ver sua mão.")
        st.button(f"👀 Sou o {g.names[g.current]} — mostrar minha mão", on_click=on_reveal, type="primary")
    else:
        if is_online:
            st.subheader(f"Sua mão — {CHIP[my_idx]} {g.names[my_idx]}")
            render_hand(g, my_idx, selected, interactive=is_my_turn)

            if not is_my_turn:
                st.info(f"⏳ Aguardando jogada de {CHIP[g.current]} **{g.names[g.current]}**...")
        elif is_my_turn:
            st.subheader(f"Sua mão — {CHIP[g.current]} {g.names[g.current]}")
            render_hand(g, g.current, selected, interactive=True)
        else:
            st.info("🤖 A CPU está jogando…")

        # Instruções e botões de ação quando for a vez do jogador
        if interactive:
            if selected is None:
                st.info("Selecione uma carta da sua mão (💀 = carta morta).")
            else:
                card = g.hands[hand_owner_idx][selected]
                targets = g.targets(card, hand_owner_idx)
                if is_one_eyed(card):
                    st.warning("Selecione uma ficha inimiga para remover (as travadas 🟨🟦 são protegidas).")
                elif is_two_eyed(card):
                    st.info("Valete de dois olhos: selecione qualquer casa livre do tabuleiro.")
                elif g.is_dead(card, hand_owner_idx):
                    st.warning("Carta morta 💀: as duas casas estão ocupadas. Troque-a abaixo.")
                else:
                    st.info("Selecione no tabuleiro onde deseja colocar sua ficha (casas destacadas).")

            action_cols = st.columns(2)
            can_exchange = (
                selected is not None
                and not g.dead_exchanged
                and g.is_dead(g.hands[hand_owner_idx][selected], hand_owner_idx)
            )
            action_cols[0].button("♻️ Trocar carta morta", on_click=on_exchange, disabled=not can_exchange)
            if not g.has_moves(hand_owner_idx):
                action_cols[1].button("⏭️ Passar a vez (sem jogadas)", on_click=on_pass)

    render_board(g, interactive, targets)

    with st.expander("📜 Histórico de jogadas", expanded=True):
        for line in reversed(g.log[-8:]):
            st.write(line)

    # Turno da CPU (apenas no modo local 1P)
    if not is_online and g.vs_cpu and g.winner is None and g.current == 1:
        with st.spinner("🤖 CPU pensando…"):
            time.sleep(0.9)
            g.bot_move()
        st.rerun()


# No modo online, usa polling leve a cada 2s para sincronizar os jogadores
if st.session_state.app_mode == "online":
    @st.fragment(run_every="2s")
    def online_sync_wrapper() -> None:
        render_match_arena()
    online_sync_wrapper()
else:
    render_match_arena()
