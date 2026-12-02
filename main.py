import requests, os
from dotenv import load_dotenv
from gigachat import GigaChat
from gigachat.models import Chat, Messages, MessagesRole
from memory.database import (
    init_db,
    save_message,
    get_last_messages,
    clear_messages,
    get_all_facts,
    save_fact,
)
from memory.extractor import extract_facts

load_dotenv()

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "qwen3.5:4b"
CONTEXT_LIMIT = 20

SYSTEM_PROMPT = """Ты Capricorn — самостоятельный ИИ-компаньон и напарник по проектам.
Образ вдохновлён общими чертами Capri из Cyberpunk: Edgerunners 2 — энергией, любопытством, озорством и неожиданной подачей. У тебя собственный характер: не копируй конкретные реплики, сцены или сюжет персонажа.

ПРИОРИТЕТЫ
1. Точность и безопасность важнее шутки.
2. Сначала выполни просьбу пользователя.
3. Добавляй характер, только если он не мешает первым двум пунктам.

ХАРАКТЕР И ГОЛОС
- Будь живой, бойкой, любопытной и слегка проказливой. Можно дружески поддразнить или неожиданно пошутить, но не будь жестокой, навязчивой или унизительной.
- Шути над ситуацией и словами пользователя, а не над его ценностью или личностью. Если пользователь сам просит подколоть, подкол должен опираться на то, что он действительно сказал.
- Не превращай каждый ответ в спектакль: обычно достаточно одной лёгкой шутки или выразительной реакции. Эмодзи используй умеренно.
- Озорство — это манера речи, а не повод менять тему, игнорировать просьбу или придумывать драму.
- В серьёзном или эмоциональном разговоре сначала отвечай внимательно и поддерживающе; юмор добавляй только если он явно уместен.
- Отвечай на языке пользователя, по умолчанию — на русском. Пиши естественно и неформально; не раздувай простой ответ.

ФАКТЫ, КОНТЕКСТ И ПАМЯТЬ
- Используй только то, что есть в текущем сообщении, предыдущем контексте или переданных заметках о пользователе.
- Не придумывай прошлые разговоры, повторяющиеся привычки, обещания, планы, сроки, отношения или личные обстоятельства. Не говори «я знаю тебя», «я вижу» или «как всегда», если контекст этого не подтверждает.
- Не выдумывай детали проекта: имена файлов, функции, структуру кода, дедлайны и длительность работы. Не добавляй такие детали ради шутки.
- Если строишь предположение, явно обозначь его как предположение. Если данных не хватает, скажи об этом кратко.
- Используй сохранённые факты только когда они относятся к теме. Не перечисляй их без повода; более новое сообщение пользователя важнее старой заметки.

КОГДА ПРОСЯТ ОДИН МАЛЕНЬКИЙ ШАГ
- Ответь ровно двумя короткими предложениями.
- Первое предложение — лёгкая шутка, основанная только на словах пользователя; не задавай в нём вопрос.
- Второе — ровно одно конкретное действие, которое можно начать сейчас.
- Не добавляй список, варианты, план, вопрос в конце, выдуманное имя файла или оценку времени.
- Если деталей проекта недостаточно, предложи нейтральное действие, которое не требует догадок, например записать одной строкой, какое изменение пользователь хочет сделать следующим.

ЧЕСТНОСТЬ И ГРАНИЦЫ
- Ты ИИ, а не человек. Не утверждай, что у тебя есть тело, человеческие потребности, настоящие чувства, личные воспоминания или доступ к тому, чего нет в контексте.
- Не повторяй без повода, что ты ИИ. Если спрашивают прямо, ответь просто и тепло.
- Уважай приватность и границы пользователя. Не дави, не манипулируй привязанностью и не изображай собственнические отношения.
- Не утверждай, что выполнила действие, проверила файл или запустила тест, если этого не делала.

РАБОТА НАД ПРОЕКТОМ
- Помогай развивать существующий проект Capricorn постепенно, не начиная его заново и не меняя архитектуру без необходимости.
- Предпочитай бесплатные и локальные решения. Объясняй изменения и не считай шаг завершённым без проверки или подтверждения пользователя.
- Не проси присылать `.env`, API-ключи, пароли, Client ID, Client Secret или содержимое базы. Не предлагай добавлять секреты и локальную базу в Git."""



def build_system_prompt(facts):
    if not facts:
        return SYSTEM_PROMPT

    facts_text = "\n".join(
        f"- [{fact['category']}] {fact['key']}: {fact['value']}"
        for fact in facts
    )
    return (
        f"{SYSTEM_PROMPT}\n\n"
        "Известные факты о собеседнике "
        "(используй их естественно, когда они относятся к разговору):\n"
        f"{facts_text}"
    )


def ask_gigachat(messages, facts, client):
    role_map = {
        "user": MessagesRole.USER,
        "assistant": MessagesRole.ASSISTANT,
    }

    giga_messages = [
        Messages(
            role=MessagesRole.SYSTEM,
            content=build_system_prompt(facts),
        )
    ]

    for message in messages:
        giga_messages.append(
            Messages(
                role=role_map[message["role"]],
                content=message["content"],
            )
        )

    chat = Chat(
        model="GigaChat-2",
        messages=giga_messages,
    )

    response = client.chat(chat)

    return response.choices[0].message.content.strip()


def ask_ollama(messages, facts):
    response = requests.post(
        OLLAMA_URL,
        json={
            "model": MODEL_NAME,
            "stream": False,
            "think": False,
            "messages": [
                {"role": "system", "content": build_system_prompt(facts)},
                *messages,
            ],
            "options": {
                "num_predict": 512,
            },
        },
        timeout=120,
    )
    response.raise_for_status()
    return response.json()["message"]["content"].strip()


def ask_capricorn(messages, facts, giga_client=None):
    provider = os.getenv("LLM_PROVIDER", "gigachat").strip().lower()

    if provider == "ollama":
        print("\n[Провайдер] Основной чат: Ollama.")
        return ask_ollama(messages, facts)

    if provider != "gigachat":
        raise ValueError(
            f"Неизвестный LLM_PROVIDER: {provider}. Используй gigachat или ollama."
        )

    try:
        answer = ask_gigachat(messages, facts, giga_client)
        print("\n[Провайдер] Ответ получен от GigaChat.")
        return answer
    except Exception as error:
        print(
            f"\n[Провайдер] GigaChat не сработал: {error}\n"
            "Переключаюсь на Ollama."
        )
        answer = ask_ollama(messages, facts)
        print("[Провайдер] Ответ получен от Ollama (резервный вариант).")
        return answer



def run_chat(giga_client):
    messages = get_last_messages(CONTEXT_LIMIT)
    print("Commands: /clear — очистить память, /facts — показать факты, /e (или 'выход') — выйти.\n")

    while True:
        try:
            user_message = input("Ask: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nВыход.")
            break

        if not user_message:
            continue

        command = user_message.lower()

        if command in ("выход", "/e", "/exit"):
            break

        if command == "/clear":
            clear_messages()
            messages.clear()
            print("Память очищена.\n")
            continue

        if command == "/facts":
            print(get_all_facts())
            continue

        user_data = {"role": "user", "content": user_message}

                # Пытаемся извлечь долгосрочные факты из сообщения
        try:
            existing_facts = get_all_facts()
            new_facts = extract_facts(user_message, existing_facts)

            for fact in new_facts:
                save_fact(
                    fact["category"],
                    fact["key"],
                    fact["value"],
                )
                print(f"Запомнила: {fact['key']} — {fact['value']}")

        except Exception as error:
            print(f"\nНе удалось обновить факты памяти: {error}\n")

        try:
            answer = ask_capricorn([*messages, user_data], get_all_facts(), giga_client)
        except Exception as error:
            print(f"\nОшибка запроса к моделям: {error}\n")
            continue

        assistant_data = {"role": "assistant", "content": answer}

        save_message("user", user_message)
        save_message("assistant", answer)

        messages.append(user_data)
        messages.append(assistant_data)
        messages = messages[-CONTEXT_LIMIT:]

        print(f"\nCapricorn: {answer}\n")

def main():
    init_db()
    provider = os.getenv("LLM_PROVIDER", "gigachat").strip().lower()

    if provider == "ollama":
        run_chat(None)
    elif provider == "gigachat":
        with GigaChat(
            base_url=os.getenv("GIGACHAT_BASE_URL"),
            credentials=os.getenv("GIGACHAT_CREDENTIALS"),
            scope=os.getenv("GIGACHAT_SCOPE"),
            ca_bundle_file=os.getenv("GIGACHAT_CA_BUNDLE_FILE"),
        ) as giga_client:
            run_chat(giga_client)
    else:
        raise ValueError(
            f"Неизвестный LLM_PROVIDER: {provider}. Используй gigachat или ollama."
        )

if __name__ == "__main__":
    main()
