import json
from openai import OpenAI
from app.config import DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, DEEPSEEK_MODEL
from app.prompts import QUESTION_REPHRASE_PROMPT,  ROUTER_PROMPT, SUMMARISER_PROMPT, SQL_PROMPT


def get_client():
    return OpenAI(api_key=DEEPSEEK_API_KEY, base_url=DEEPSEEK_BASE_URL)


def resolve_question_with_memory(question, messages):
    if not messages:
        return question
    history_text = "\n".join(
        f'{message["role"]}: {message["content"]}'
        for message in messages[-6:]
    )
    prompt = QUESTION_REPHRASE_PROMPT.format(
        question = question,
        history_text = history_text
    )
    response = get_client().chat.completions.create(
        model=DEEPSEEK_MODEL,
        messages=[
            {"role": "system", "content": "You are a helpful assisstant."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.2,
    )
    return response.choices[0].message.content



def classify_question(question):
    response = get_client().chat.completions.create(
        model=DEEPSEEK_MODEL,
        messages=[
            {"role": "system", "content": ROUTER_PROMPT},
            {"role": "user", "content": "Return JSON for this question:\n" + question},
        ],
        response_format={"type": "json_object"},
        temperature=0,
    )
    return json.loads(response.choices[0].message.content)

def generate_sql_query(question):
    # schema = get_database_schema()
    prompt = SQL_PROMPT.format(question = question)
    response = get_client().chat.completions.create(
        model=DEEPSEEK_MODEL,
        messages=[
            {"role": "system", "content": "You are NovaAssist, a sql query generator."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.2,
    )
    return response.choices[0].message.content



def create_final_answer(question, route, vector_context, database_context):
    prompt = SUMMARISER_PROMPT.format(
        question = question,
        route = route,
        vector_context = vector_context,
        database_context = database_context,
    )

    response = get_client().chat.completions.create(
        model=DEEPSEEK_MODEL,
        messages=[
            {"role": "system", "content": "You are NovaAssist, a concise e-commerce support assistant."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.2,
    )
    return response.choices[0].message.content
