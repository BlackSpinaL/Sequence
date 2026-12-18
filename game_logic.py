"""
game_logic.py — Regras puras do SEQUENCE (sem nenhuma dependência de Streamlit).

Toda a lógica do jogo vive aqui: tabuleiro, baralho, Valetes, carta morta,
detecção de sequências, vitória e a IA do oponente. A interface (app.py) apenas
chama os métodos da classe `Game` e desenha o estado resultante.

Convenções:
  * Carta  = tupla (rank, naipe), ex.: ("10", "♥"), ("J", "♣").
  * Jogador = 0 ou 1.  Jogador 0 usa fichas azuis, jogador 1 usa fichas vermelhas.
  * Casa   = tupla (linha, coluna), de (0, 0) a (9, 9).
"""
from __future__ import annotations

import random
from typing import Optional

Card = tuple  # (rank, suit)
Cell = tuple  # (row, col)

# --------------------------------------------------------------------------- #
# Constantes
# --------------------------------------------------------------------------- #
SIZE = 10
RANKS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]
SUITS = ["♠", "♥", "♦", "♣"]
ONE_EYED_SUITS = {"♠", "♥"}  # Valetes laterais: removem ficha do oponente
TWO_EYED_SUITS = {"♣", "♦"}  # Valetes frontais: curinga (qualquer casa livre)
CORNERS = frozenset({(0, 0), (0, 9), (9, 0), (9, 9)})  # Casas curinga
SEQUENCES_TO_WIN = 2  # 2 jogadores / 2 equipes
HAND_SIZE = 7  # 7 cartas para 2 jogadores (regra oficial)

# Layout oficial do tabuleiro 10x10. "FREE" = casa curinga (canto).
_BOARD_TEXT = """
FREE 2♠ 3♠ 4♠ 5♠ 6♠ 7♠ 8♠ 9♠ FREE
6♣ 5♣ 4♣ 3♣ 2♣ A♥ K♥ Q♥ 10♥ 10♠
7♣ A♠ 2♦ 3♦ 4♦ 5♦ 6♦ 7♦ 9♥ Q♠
8♣ K♠ 6♣ 5♣ 4♣ 3♣ 2♣ 8♦ 8♥ K♠
9♣ Q♠ 7♣ 6♥ 5♥ 4♥ A♥ 9♦ 7♥ A♠
10♣ 10♠ 8♣ 7♥ 2♥ 3♥ K♥ 10♦ 6♥ 2♦
Q♣ 9♠ 9♣ 8♥ 9♥ 10♥ Q♥ Q♦ 5♥ 3♦
K♣ 8♠ 10♣ Q♣ K♣ A♣ A♦ K♦ 4♥ 4♦
A♣ 7♠ 6♠ 5♠ 4♠ 3♠ 2♠ 2♥ 3♥ 5♦
FREE A♦ K♦ Q♦ 10♦ 9♦ 8♦ 7♦ 6♦ FREE
"""


def _parse_board(text: str) -> list[list[Optional[Card]]]:
    rows = []
    for line in text.strip().splitlines():
        rows.append([None if t == "FREE" else (t[:-1], t[-1]) for t in line.split()])
    return rows


BOARD: list[list[Optional[Card]]] = _parse_board(_BOARD_TEXT)

# Índice reverso: carta -> as 2 casas onde ela aparece no tabuleiro.
CARD_CELLS: dict[Card, list[Cell]] = {}
for _r in range(SIZE):
    for _c in range(SIZE):
        _card = BOARD[_r][_c]
        if _card is not None:
            CARD_CELLS.setdefault(_card, []).append((_r, _c))

# Todas as janelas de 5 casas em linha (horizontal, vertical e 2 diagonais).
DIRECTIONS = [(0, 1), (1, 0), (1, 1), (1, -1)]


def _build_windows() -> list[tuple]:
    windows = []
    for r in range(SIZE):
        for c in range(SIZE):
            for dr, dc in DIRECTIONS:
                end_r, end_c = r + 4 * dr, c + 4 * dc
                if 0 <= end_r < SIZE and 0 <= end_c < SIZE:
                    windows.append(tuple((r + i * dr, c + i * dc) for i in range(5)))
    return windows


WINDOWS = _build_windows()

# Peso heurístico de uma janela conforme nº de fichas alinhadas (usado pela IA).
_WEIGHT = [0, 1, 3, 10, 60, 50000]


def build_deck() -> list[Card]:
    """2 baralhos completos de 52 cartas = 104 cartas."""
    return [(rank, suit) for _ in range(2) for suit in SUITS for rank in RANKS]


def is_jack(card: Card) -> bool:
    return card[0] == "J"


def is_two_eyed(card: Card) -> bool:
    return is_jack(card) and card[1] in TWO_EYED_SUITS


def is_one_eyed(card: Card) -> bool:
    return is_jack(card) and card[1] in ONE_EYED_SUITS


def card_text(card: Card) -> str:
    return f"{card[0]}{card[1]}"


# --------------------------------------------------------------------------- #
# Estado e regras do jogo
# --------------------------------------------------------------------------- #
class Game:
    """Estado completo de uma partida para 2 jogadores."""

    def __init__(self, vs_cpu: bool = True, seed: Optional[int] = None):
        self.rng = random.Random(seed)
        self.vs_cpu = vs_cpu
        self.names = ["Você", "CPU"] if vs_cpu else ["Jogador 1", "Jogador 2"]

        self.board: list[list[Optional[int]]] = [[None] * SIZE for _ in range(SIZE)]
        self.deck: list[Card] = build_deck()
        self.rng.shuffle(self.deck)
        self.hands: list[list[Card]] = [[], []]
        self.discards: list[list[Card]] = [[], []]
        for _ in range(HAND_SIZE):
            for p in (0, 1):
                self.hands[p].append(self.deck.pop())

        # Sequências já completadas e travadas: lista de conjuntos de casas.
        self.sequences: list[list[frozenset]] = [[], []]
        self.current = 0
        self.winner: Optional[int] = None  # 0, 1 ou -1 (empate)
        self.dead_exchanged = False  # 1 troca de carta morta por turno
        self.last_move: Optional[Cell] = None
        self.passes = 0  # passes seguidos (detecta empate travado)
        self.log: list[str] = ["Partida iniciada. Boa sorte!"]

    # ------------------------------ consultas ------------------------------- #
    def locked_cells(self, player: int) -> set:
        """Casas protegidas por sequências completas do jogador."""
        out: set = set()
        for seq in self.sequences[player]:
            out |= seq
        return out

    def targets(self, card: Card, player: int) -> set:
        """Casas onde `player` pode jogar `card` agora."""
        if is_two_eyed(card):  # curinga: qualquer casa livre (exceto cantos)
            return {
                (r, c)
                for r in range(SIZE)
                for c in range(SIZE)
                if (r, c) not in CORNERS and self.board[r][c] is None
            }
        if is_one_eyed(card):  # remove ficha inimiga que não esteja travada
            opp = 1 - player
            locked = self.locked_cells(opp)
            return {
                (r, c)
                for r in range(SIZE)
                for c in range(SIZE)
                if self.board[r][c] == opp and (r, c) not in locked
            }
        return {(r, c) for (r, c) in CARD_CELLS[card] if self.board[r][c] is None}

    def is_dead(self, card: Card, player: int) -> bool:
        """Carta morta: nenhuma jogada possível com ela.

        Para cartas comuns é exatamente a regra oficial (as 2 casas ocupadas).
        Estendemos aos Valetes de um olho sem alvo, evitando travar a partida.
        """
        return not self.targets(card, player)

    def has_moves(self, player: int) -> bool:
        return any(self.targets(card, player) for card in self.hands[player])

    def _is_chip(self, player: int, cell: Cell) -> bool:
        """Casa conta como ficha do jogador? (cantos contam para todos)."""
        return cell in CORNERS or self.board[cell[0]][cell[1]] == player

    # ------------------------------- ações ---------------------------------- #
    def play(self, player: int, hand_idx: int, cell: Cell) -> tuple[bool, str]:
        """Joga a carta `hand_idx` na casa `cell`. Retorna (ok, mensagem)."""
        if self.winner is not None:
            return False, "A partida já terminou."
        if player != self.current:
            return False, "Não é a sua vez."
        if not 0 <= hand_idx < len(self.hands[player]):
            return False, "Selecione uma carta da sua mão."
        card = self.hands[player][hand_idx]
        if cell not in self.targets(card, player):
            if is_one_eyed(card):
                return False, "Escolha uma ficha inimiga que não faça parte de uma sequência."
            if is_two_eyed(card):
                return False, "Escolha uma casa livre (os cantos não recebem fichas)."
            return False, f"Essa casa não corresponde a {card_text(card)} ou já está ocupada."

        r, c = cell
        name = self.names[player]
        if is_one_eyed(card):
            self.board[r][c] = None
            msg = f"{name} usou {card_text(card)} e removeu uma ficha em ({r + 1},{c + 1})."
        else:
            self.board[r][c] = player
            what = "curinga " if is_two_eyed(card) else ""
            msg = f"{name} jogou {what}{card_text(card)} em ({r + 1},{c + 1})."
        self.hands[player].pop(hand_idx)
        self.discards[player].append(card)
        self.last_move = cell
        self.passes = 0

        if not is_one_eyed(card):
            new_seqs = self._update_sequences(player, cell)
            if new_seqs:
                msg += f" 🎉 Sequência completa! ({len(self.sequences[player])}/{SEQUENCES_TO_WIN})"
        self.log.append(msg)

        if len(self.sequences[player]) >= SEQUENCES_TO_WIN:
            self.winner = player
            self.log.append(f"🏆 {name} venceu a partida!")
            return True, msg

        self._draw(player)
        self._end_turn()
        return True, msg

    def exchange_dead(self, player: int, hand_idx: int) -> tuple[bool, str]:
        """Troca uma carta morta por uma nova (1 vez por turno), sem encerrar o turno."""
        if self.winner is not None or player != self.current:
            return False, "Não é a sua vez."
        if self.dead_exchanged:
            return False, "Você já trocou uma carta morta neste turno."
        if not 0 <= hand_idx < len(self.hands[player]):
            return False, "Selecione uma carta da sua mão."
        card = self.hands[player][hand_idx]
        if not self.is_dead(card, player):
            return False, "Essa carta ainda pode ser jogada — não é uma carta morta."
        self.hands[player].pop(hand_idx)
        self.discards[player].append(card)
        self._draw(player)
        self.dead_exchanged = True
        msg = f"{self.names[player]} descartou a carta morta {card_text(card)} e comprou outra."
        self.log.append(msg)
        return True, msg

    def pass_turn(self, player: int) -> tuple[bool, str]:
        """Passa a vez — só permitido se não houver nenhuma jogada possível."""
        if self.winner is not None or player != self.current:
            return False, "Não é a sua vez."
        if self.has_moves(player):
            return False, "Você ainda tem jogadas disponíveis."
        if not self.dead_exchanged and self.hands[player]:
            return False, "Troque uma carta morta antes de passar a vez."
        msg = f"{self.names[player]} não tem jogadas e passou a vez."
        self.log.append(msg)
        self.passes += 1
        if self.passes >= 4:
            self.winner = -1
            self.log.append("🤝 Ninguém consegue jogar: empate.")
            return True, msg
        self._end_turn()
        return True, msg

    # ------------------------------ internos -------------------------------- #
    def _draw(self, player: int) -> None:
        if not self.deck:  # embaralha todos os descartes em um novo monte
            self.deck = self.discards[0] + self.discards[1]
            self.discards = [[], []]
            self.rng.shuffle(self.deck)
            if self.deck:
                self.log.append("♻️ O monte acabou: os descartes foram embaralhados.")
        if self.deck:
            self.hands[player].append(self.deck.pop())

    def _end_turn(self) -> None:
        self.current = 1 - self.current
        self.dead_exchanged = False

    def _update_sequences(self, player: int, cell: Cell) -> list:
        """Registra novas sequências formadas pela ficha recém-colocada.

        Regras: 5 fichas seguidas (cantos contam como curinga); duas sequências
        do mesmo jogador podem compartilhar no máximo 1 casa.
        """
        r, c = cell
        found = []
        for dr, dc in DIRECTIONS:
            for start in range(-4, 1):
                cells = [(r + dr * (start + i), c + dc * (start + i)) for i in range(5)]
                if not all(0 <= x < SIZE and 0 <= y < SIZE for x, y in cells):
                    continue
                if not all(self._is_chip(player, x) for x in cells):
                    continue
                fs = frozenset(cells)
                if fs in self.sequences[player]:
                    continue
                if any(len(fs & s) > 1 for s in self.sequences[player]):
                    continue  # reaproveitaria mais de 1 ficha de outra sequência
                self.sequences[player].append(fs)
                found.append(fs)
        return found

    # --------------------------------- IA ----------------------------------- #
    def _evaluate(self, player: int, locked: list) -> float:
        """Heurística: valoriza linhas abertas minhas e penaliza as do oponente."""
        opp = 1 - player
        score = 0.0
        for w in WINDOWS:
            mine = theirs = wild = 0
            for cell in w:
                if cell in CORNERS:
                    wild += 1
                    continue
                v = self.board[cell[0]][cell[1]]
                if v == player:
                    mine += 1
                elif v == opp:
                    theirs += 1
            if theirs == 0 and mine > 0:
                if sum(1 for x in w if x in locked[player]) <= 1:
                    score += _WEIGHT[mine + wild]
            elif mine == 0 and theirs > 0:
                if sum(1 for x in w if x in locked[opp]) <= 1:
                    score -= _WEIGHT[theirs + wild] * 1.15  # defende com leve prioridade
        return score

    def bot_move(self) -> str:
        """Executa o turno completo da CPU (troca carta morta + melhor jogada)."""
        p = self.current
        # 1) Troca uma carta morta, se houver.
        if not self.dead_exchanged:
            for i, card in enumerate(self.hands[p]):
                if self.is_dead(card, p):
                    self.exchange_dead(p, i)
                    break

        # 2) Avalia todas as jogadas possíveis por simulação (aplica e desfaz).
        locked = [self.locked_cells(0), self.locked_cells(1)]
        best_score, best = -1e18, None
        seen: set = set()
        for i, card in enumerate(self.hands[p]):
            if card in seen:
                continue
            seen.add(card)
            for cell in self.targets(card, p):
                r, c = cell
                previous = self.board[r][c]
                self.board[r][c] = None if is_one_eyed(card) else p
                score = self._evaluate(p, locked)
                self.board[r][c] = previous
                if is_jack(card):
                    score -= 8  # guarda Valetes para momentos decisivos
                score += self.rng.random()  # desempate aleatório
                if score > best_score:
                    best_score, best = score, (i, cell)

        if best is None:
            ok, msg = self.pass_turn(p)
            return msg
        _, msg = self.play(p, best[0], best[1])
        return msg
