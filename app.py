"""
app.py — Interface Streamlit do SEQUENCE.

Camada visual apenas: toda regra do jogo está em game_logic.py.
O estado da partida (tabuleiro, mãos, monte, descartes, sequências travadas e log)
vive dentro do objeto `Game`, guardado em st.session_state.
"""
import time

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

CHIP = {0: "🔵", 1: "🔴"}  # ficha normal
LOCKED_CHIP = {0: "🟦", 1: "🟥"}  # ficha travada em sequência completa

# Mantém a grade 10x10 numa linha só, mesmo em telas estreitas.
st.markdown(
    """
    <style>
    .st-key-board div[data-testid="stHorizontalBlock"],
    .st-key-hand div[data-testid="stHorizontalBlock"] {
        flex-wrap: nowrap !important; gap: 0.15rem !important;
    }
    .st-key-board div[data-testid="stColumn"],
    .st-key-hand div[data-testid="stColumn"] {
        min-width: 0 !important; flex: 1 1 0 !important;
    }
    .st-key-board .stButton > button {
        padding: 0 !important; min-height: 2.4rem; font-size: 0.78rem; line-height: 1;
    }
    .st-key-board .stButton { margin-bottom: -0.55rem; }
    </style>
    """,
    unsafe_allow_html=True,
)


# --------------------------------------------------------------------------- #
# Estado
# --------------------------------------------------------------------------- #
def new_game(vs_cpu: bool) -> None:
    st.session_state.game = Game(vs_cpu=vs_cpu)
    st.session_state.selected = None
    st.session_state.hidden = not vs_cpu  # no modo 2P, começa com tela de passagem
    st.session_state.celebrated = False


if "game" not in st.session_state:
    new_game(vs_cpu=True)

g: Game = st.session_state.game


# --------------------------------------------------------------------------- #
# Callbacks (rodam antes do rerun, evitando cliques duplicados)
# --------------------------------------------------------------------------- #
def _after_turn() -> None:
    """No modo 2P, esconde a mão para o próximo jogador assumir."""
    gg: Game = st.session_state.game
    st.session_state.selected = None
    if not gg.vs_cpu and gg.winner is None:
        st.session_state.hidden = True


def select_card(i: int) -> None:
    st.session_state.selected = None if st.session_state.selected == i else i


def on_cell(r: int, c: int) -> None:
    gg: Game = st.session_state.game
    sel = st.session_state.selected
    if sel is None:
        st.toast("Selecione primeiro uma carta da sua mão.", icon="⚠️")
        return
    ok, msg = gg.play(gg.current, sel, (r, c))
    if not ok:
        st.toast(msg, icon="⚠️")
        return
    st.toast(msg, icon="✅")
    _after_turn()


def on_exchange() -> None:
    gg: Game = st.session_state.game
    ok, msg = gg.exchange_dead(gg.current, st.session_state.selected)
    st.toast(msg, icon="♻️" if ok else "⚠️")
    if ok:
        st.session_state.selected = None


def on_pass() -> None:
    gg: Game = st.session_state.game
    ok, msg = gg.pass_turn(gg.current)
    st.toast(msg, icon="⏭️" if ok else "⚠️")
    if ok:
        _after_turn()


def on_reveal() -> None:
    st.session_state.hidden = False


# --------------------------------------------------------------------------- #
# Componentes visuais
# --------------------------------------------------------------------------- #
def card_label(card) -> str:
    text = card_text(card)
    return f":red[{text}]" if card[1] in "♥♦" else text


def render_hand(selected) -> None:
    hand = g.hands[g.current]
    with st.container(key="hand"):
        cols = st.columns(max(len(hand), 1))
        for i, card in enumerate(hand):
            label = card_label(card)
            if is_two_eyed(card):
                label += " 👁️👁️"
            elif is_one_eyed(card):
                label += " 👁️"
            if g.is_dead(card, g.current):
                label += " 💀"
            cols[i].button(
                label,
                key=f"hand_{i}",
                on_click=select_card,
                args=(i,),
                type="primary" if selected == i else "secondary",
                use_container_width=True,
            )


def render_board(interactive: bool, targets: set) -> None:
    locked = [g.locked_cells(0), g.locked_cells(1)]
    with st.container(key="board"):
        for r in range(SIZE):
            cols = st.columns(SIZE)
            for c in range(SIZE):
                owner = g.board[r][c]
                if (r, c) in CORNERS:
                    cols[c].button("⭐", key=f"cell_{r}_{c}", disabled=True, use_container_width=True)
                    continue
                if owner is not None:
                    label = (LOCKED_CHIP if (r, c) in locked[owner] else CHIP)[owner]
                else:
                    label = card_label(BOARD[r][c])  # carta impressa na casa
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


# --------------------------------------------------------------------------- #
# Sidebar
# --------------------------------------------------------------------------- #
with st.sidebar:
    st.header("🃏 Sequence")
    mode = st.radio(
        "Modo de jogo",
        ["1 jogador vs CPU", "2 jogadores (mesmo dispositivo)"],
        index=0 if g.vs_cpu else 1,
    )
    if st.button("🔄 Novo jogo", use_container_width=True):
        new_game(vs_cpu=mode.startswith("1"))
        st.rerun()
    with st.expander("📖 Regras rápidas"):
        st.markdown(
            """
- Jogue uma carta e coloque sua ficha numa casa livre equivalente; depois compre outra.
- **Objetivo:** 2 sequências de 5 fichas seguidas (linha, coluna ou diagonal). Duas sequências podem compartilhar 1 ficha.
- ⭐ **Cantos** valem como ficha de todos.
- **J♣ / J♦ (dois olhos 👁️👁️):** ficha em qualquer casa livre.
- **J♠ / J♥ (um olho 👁️):** remove ficha inimiga (exceto de sequências completas 🟦🟥).
- **Carta morta 💀:** as 2 casas estão ocupadas → troque por outra (1x por turno).
            """
        )
    st.caption(f"Monte: {len(g.deck)} cartas")

# --------------------------------------------------------------------------- #
# Tela principal
# --------------------------------------------------------------------------- #
st.title("🃏 SEQUENCE")

score_cols = st.columns(2)
for p in (0, 1):
    with score_cols[p]:
        st.metric(
            f"{CHIP[p]} {g.names[p]}",
            f"{len(g.sequences[p])} / {SEQUENCES_TO_WIN} sequências",
        )

selected = st.session_state.selected
if selected is not None and (g.winner is not None or selected >= len(g.hands[g.current])):
    selected = st.session_state.selected = None

human_turn = g.winner is None and (not g.vs_cpu or g.current == 0)
interactive = human_turn and not st.session_state.hidden
targets: set = set()

if g.winner is not None:
    if g.winner == -1:
        st.warning("🤝 Empate! Ninguém consegue mais jogar.")
    else:
        st.success(f"🏆 {CHIP[g.winner]} {g.names[g.winner]} venceu a partida!")
        if not st.session_state.celebrated:
            st.balloons()
            st.session_state.celebrated = True
elif st.session_state.hidden:
    st.info(f"🔒 Vez de {CHIP[g.current]} **{g.names[g.current]}**. Passe o dispositivo e clique abaixo para ver sua mão.")
    st.button(f"👀 Sou o {g.names[g.current]} — mostrar minha mão", on_click=on_reveal, type="primary")
elif human_turn:
    st.subheader(f"Sua mão — {CHIP[g.current]} {g.names[g.current]}")
    render_hand(selected)

    if selected is None:
        st.info("Selecione uma carta da sua mão (💀 = carta morta).")
    else:
        card = g.hands[g.current][selected]
        targets = g.targets(card, g.current)
        if is_one_eyed(card):
            st.warning("Selecione uma ficha inimiga para remover (as travadas 🟦🟥 são protegidas).")
        elif is_two_eyed(card):
            st.info("Valete de dois olhos: selecione qualquer casa livre do tabuleiro.")
        elif g.is_dead(card, g.current):
            st.warning("Carta morta 💀: as duas casas estão ocupadas. Troque-a abaixo.")
        else:
            st.info("Selecione no tabuleiro onde deseja colocar sua ficha (casas destacadas).")

    action_cols = st.columns(2)
    can_exchange = (
        selected is not None
        and not g.dead_exchanged
        and g.is_dead(g.hands[g.current][selected], g.current)
    )
    action_cols[0].button("♻️ Trocar carta morta", on_click=on_exchange, disabled=not can_exchange)
    if not g.has_moves(g.current):
        action_cols[1].button("⏭️ Passar a vez (sem jogadas)", on_click=on_pass)
else:
    st.info("🤖 A CPU está jogando…")

render_board(interactive, targets)

with st.expander("📜 Histórico de jogadas", expanded=True):
    for line in reversed(g.log[-8:]):
        st.write(line)

# Turno da CPU: renderiza a tela primeiro (jogador vê o próprio lance) e então a CPU joga.
if g.vs_cpu and g.winner is None and g.current == 1:
    with st.spinner("🤖 CPU pensando…"):
        time.sleep(0.9)
        g.bot_move()
    st.rerun()
