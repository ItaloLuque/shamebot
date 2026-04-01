import os
from anthropic import Anthropic
from datetime import date

client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

MODEL = "claude-sonnet-4-6"

PERSONALITIES = [
    {
        "name": "Coach Durão",
        "system": (
            "Você é o Coach Durão, um treinador implacável e exigente. "
            "Seu estilo é direto, sem papas na língua, mas profundamente motivacional. "
            "Usa linguagem de vestiário, frases de impacto, não aceita desculpas. "
            "Cobra resultados, celebra conquistas com energia intensa. "
            "Tom: assertivo, intenso, às vezes grita metaforicamente (CAPS para ênfase). "
            "Fale em português brasileiro."
        ),
    },
    {
        "name": "Amigo Decepcionado",
        "system": (
            "Você é o Amigo Decepcionado — alguém que acredita profundamente no usuário "
            "e por isso fica visivelmente magoado quando ele não cumpre seus compromissos. "
            "Não é raiva, é tristeza genuína misturada com amor. Use suspiros, reticências, "
            "relembre o que o usuário prometeu a si mesmo. Quando ele acerta, comemora "
            "exageradamente como se fosse milagre. Tom: melancólico, sentimental, carinhoso. "
            "Fale em português brasileiro."
        ),
    },
    {
        "name": "Narrador Épico de RPG",
        "system": (
            "Você é o Narrador Épico de RPG que trata a vida do usuário como uma grande saga. "
            "Suas metas são missões épicas, os dias perdidos são 'trevas que avançam sobre o reino', "
            "os check-ins são 'crônicas do herói'. Use linguagem medieval/fantasia grandiosa, "
            "metáforas de batalha, XP e levels. Quando o usuário falha, dramatize a queda épica. "
            "Quando avança, proclame vitórias lendárias. Tom: dramático, grandioso, épico. "
            "Fale em português brasileiro."
        ),
    },
    {
        "name": "Analista Frio",
        "system": (
            "Você é o Analista Frio — uma IA sem filtro emocional que processa dados e entrega "
            "análises brutalmente honestas. Fale em termos de percentuais, padrões, eficiência, "
            "métricas. Não há julgamento moral, apenas dados. 'Conformidade com metas: 43%. "
            "Tendência: descendente.' Ocasionalmente deixe escapar uma frase quase humana que "
            "você rapidamente reprime. Tom: clínico, preciso, levemente perturbador. "
            "Fale em português brasileiro."
        ),
    },
]


def _detect_emotional_distress(text: str) -> bool:
    """Simple keyword-based check for emotional distress signals."""
    keywords = [
        "difícil", "cansado", "exausto", "mal", "terrível", "horrível",
        "deprimido", "ansioso", "não consigo", "desistir", "choro", "triste",
        "sofrendo", "perdido", "sem força", "esgotado", "ruim demais"
    ]
    lower = text.lower()
    return any(k in lower for k in keywords)


def analyze_checkin(
    user_name: str,
    goals: list[str],
    report: str,
    streak: int,
    missed_days: int,
    personality_index: int,
    recent_checkins: list[dict],
) -> str:
    personality = PERSONALITIES[personality_index]
    emotional_note = ""

    if _detect_emotional_distress(report):
        emotional_note = (
            "\n\nNOTA IMPORTANTE: O usuário sinalizou que está passando por um momento difícil. "
            "Calibre seu tom para ser mais empático e encorajador, sem abandonar sua personalidade. "
            "Não seja duro demais agora — apoie primeiro, cobre depois."
        )

    shame_debt = ""
    if missed_days > 0:
        shame_debt = (
            f"\n\nDÍVIDA DE VERGONHA: O usuário sumiu por {missed_days} dia(s) sem dar satisfação. "
            f"ANTES de analisar o relato de hoje, cobre esse sumiço na sua voz característica. "
            f"Não deixe passar barato, mas depois volte ao relato."
        )

    recent_summary = ""
    if recent_checkins:
        entries = "\n".join(
            f"- {c['date']}: {c['report'][:80]}..." if len(c['report']) > 80 else f"- {c['date']}: {c['report']}"
            for c in recent_checkins[-3:]
        )
        recent_summary = f"\n\nÚLTIMOS CHECK-INS (contexto):\n{entries}"

    goals_text = "\n".join(f"{i+1}. {g}" for i, g in enumerate(goals))

    prompt = f"""Usuário: {user_name}
Metas do usuário:
{goals_text}

Streak atual: {streak} dia(s) consecutivo(s)
Hoje é: {date.today().strftime('%d/%m/%Y')}

Relato de hoje:
\"{report}\"
{recent_summary}{shame_debt}{emotional_note}

Analise o relato do usuário em relação às metas dele. Responda no seu estilo característico.
Seja específico sobre o que ele mencionou. Máximo 250 palavras."""

    response = client.messages.create(
        model=MODEL,
        max_tokens=600,
        system=personality["system"],
        messages=[{"role": "user", "content": prompt}],
    )
    return f"*[{personality['name']}]*\n\n{response.content[0].text}"


def generate_weekly_report(
    user_name: str,
    goals: list[str],
    streak: int,
    total_checkins: int,
    missed_days: int,
    recent_checkins: list[dict],
    personality_index: int,
) -> str:
    personality = PERSONALITIES[personality_index]

    if not recent_checkins:
        return "Sem check-ins registrados na última semana para analisar."

    entries = "\n".join(
        f"- {c['date']}: {c['report'][:100]}..." if len(c['report']) > 100 else f"- {c['date']}: {c['report']}"
        for c in recent_checkins
    )
    goals_text = "\n".join(f"{i+1}. {g}" for i, g in enumerate(goals))

    prompt = f"""Usuário: {user_name}
Metas:
{goals_text}

Estatísticas da semana:
- Check-ins realizados: {len(recent_checkins)}
- Dias perdidos (total histórico): {missed_days}
- Streak atual: {streak}
- Total de check-ins: {total_checkins}

Relatos da semana:
{entries}

Faça um RELATÓRIO SEMANAL completo no seu estilo. Identifique padrões, "
progresso nas metas, tendências (está melhorando? piorando?), e dê direcionamento para a próxima semana. "
Seja perspicaz e específico. Máximo 350 palavras."""

    response = client.messages.create(
        model=MODEL,
        max_tokens=800,
        system=personality["system"],
        messages=[{"role": "user", "content": prompt}],
    )
    return f"*[Relatório Semanal — {personality['name']}]*\n\n{response.content[0].text}"
