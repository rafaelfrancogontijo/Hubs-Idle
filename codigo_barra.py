"""O código de conjunto do jogo ("HB1:..."): ler e montar.

Formato (lido do próprio jogo em 22/12): base64 url de [flags][luta?][n][regra...][crc8 polinômio 7].
Regra: [ação][flags][condições?][monstros excluídos?]. A ordem das ações é a lista ACOES (posição + 1).
Condições, alvo e luta são copiados como estão: o bot só troca, tira e reordena regras inteiras.
"""
import base64

ACOES = """light-healing wound-cleansing intense-healing ultimate-healing heal-friend mass-healing haste strong-haste charge
swift-foot magic-shield blood-rage protector sharpshooter divine-healing salvation apprentices-strike energy-strike terra-strike
flame-strike ice-strike death-strike ethereal-spear divine-missile strong-ethereal-spear strong-terra-strike strong-ice-strike
ultimate-terra-strike ultimate-ice-strike strong-flame-strike strong-energy-strike ultimate-flame-strike ultimate-energy-strike
berserk groundshaker brutal-strike annihilation whirlwind-throw lesser-front-sweep front-sweep fierce-berserk challenge fire-wave
energy-beam great-energy-beam energy-wave great-fire-wave rage-of-the-skies hells-core ice-wave terra-wave strong-ice-wave
wrath-of-nature eternal-winter divine-caldera chivalrous-challenge lesser-health-potion health-potion strong-health-potion
great-health-potion ultimate-health-potion supreme-health-potion mana-potion strong-mana-potion great-mana-potion
ultimate-mana-potion great-spirit-potion ultimate-spirit-potion explosion-rune fireball-rune great-fireball-rune avalanche-rune
thunderstorm-rune stone-shower-rune heavy-magic-missile-rune icicle-rune holy-missile-rune sudden-death-rune
ultimate-healing-rune fair-wound-cleansing intense-wound-cleansing natures-embrace sap-strength expose-weakness divine-dazzle
executioners-throw divine-grenade divine-empowerment great-death-beam terra-burst ice-burst avatar-of-steel avatar-of-light
avatar-of-storm avatar-of-nature""".split()


def de_nome(nome: str) -> str:
    """"Hell's Core" -> "hells-core" (o identificador do jogo)."""
    return nome.lower().replace("'", "").replace(" ", "-")


def _crc(dados: bytes) -> int:
    n = 0
    for b in dados:
        n ^= b
        for _ in range(8):
            n = ((n << 1) ^ 7) & 255 if n & 128 else (n << 1) & 255
    return n


def ler(codigo: str) -> tuple[bytes, list[tuple[str, bytes]]]:
    """(cabeçalho de luta, [(ação, resto da regra em bytes), ...])."""
    texto = codigo.split("HB1:", 1)[1].split()[0]
    d = base64.urlsafe_b64decode(texto + "=" * (-len(texto) % 4))
    if _crc(d[:-1]) != d[-1]:
        raise ValueError("código estragado")
    i = 0

    def u8():
        nonlocal i
        i += 1
        return d[i - 1]

    def varint():
        while u8() & 128:
            pass

    luta = bytes([u8()])
    if luta[0] & 1:
        luta += bytes([u8()])
    regras = []
    for _ in range(u8()):
        nome, inicio = ACOES[u8() - 1], i
        flags = u8()
        if flags & 2:                                   # condições próprias
            for _ in range(u8()):
                u8(), u8(), varint()
        if flags & 4:                                   # monstros excluídos
            for _ in range(u8()):
                n = u8()
                i += n
        regras.append((nome, d[inicio:i]))
    if i != len(d) - 1:
        raise ValueError("sobrou coisa no código: o formato mudou")
    return luta, regras


def montar(luta: bytes, regras: list[tuple[str, bytes]]) -> str:
    d = luta + bytes([len(regras)]) + b"".join(bytes([ACOES.index(n) + 1]) + resto for n, resto in regras)
    return "HB1:" + base64.urlsafe_b64encode(d + bytes([_crc(d)])).decode().rstrip("=")


SEMPRE = bytes([0])                                     # ligada, condição padrão do jogo


def trocar_ataques(codigo: str, ataques: list[str], todos: list[str]) -> str:
    """O mesmo conjunto com estes ataques nesta ordem (no lugar onde o primeiro ataque estava). Ataque que já estava
    mantém a condição que tinha; o resto do conjunto não muda. `todos`: os nomes que contam como ataque."""
    luta, regras = ler(codigo)
    de_ataque = {de_nome(n) for n in todos}
    antes = dict((n, r) for n, r in regras if n in de_ataque)
    posicao = next((i for i, (n, _) in enumerate(regras) if n in de_ataque), len(regras))
    resto = [(n, r) for n, r in regras if n not in de_ataque]
    novos = [(n, antes.get(n, SEMPRE)) for n in map(de_nome, ataques)]
    return montar(luta, resto[:posicao] + novos + resto[posicao:])
