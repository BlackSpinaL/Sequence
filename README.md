# 🃏 Sequence — versão digital em Streamlit

Adaptação fiel das regras oficiais do jogo de tabuleiro **SEQUENCE** para 2 jogadores
(humano vs CPU ou *pass-and-play* local), feita em Python + Streamlit.

## Regras implementadas
- Tabuleiro 10x10 oficial: 4 cantos curinga ⭐ e 48 cartas (sem Valetes) aparecendo 2x.
- Baralho de 104 cartas (2 baralhos), 7 cartas por jogador.
- Valetes de dois olhos (♣ ♦): ficha em qualquer casa livre.
- Valetes de um olho (♠ ♥): removem ficha inimiga que não esteja numa sequência completa.
- Carta morta: troca de 1 carta por turno.
- Vitória: 2 sequências de 5 (duas sequências podem compartilhar 1 ficha).

## Rodando localmente
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

## Testes
```bash
pip install pytest
pytest -q
```

## Estrutura
```
.
├── app.py               # interface Streamlit
├── game_logic.py        # regras puras + IA (sem Streamlit)
├── requirements.txt
├── tests/test_game_logic.py
└── .streamlit/config.toml
```

## Deploy
Publicado no [Streamlit Community Cloud](https://streamlit.io/cloud) apontando para `app.py`.

> Projeto de fãs, sem fins comerciais. SEQUENCE é marca de seus respectivos titulares.
