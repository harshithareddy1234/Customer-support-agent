from app.database import query_database
from app.llm import classify_question, create_final_answer, generate_sql_query
from app.vector_db import search_documents


def answer_question(question):
    route_data = classify_question(question)
    print('----route\n', route_data)
    route = route_data["route"]

    vector_context = []
    database_context = {}
    if route == "vector":
        vector_context = search_documents(question)

    if route == "database":
        query = generate_sql_query(question)
        print('------query\n', query, type(query))
        database_context = query_database(query)

    if route == "mixed":
        vector_context = search_documents(question)
        print('------vector_context\n', vector_context, type(vector_context))
        query = generate_sql_query(question + "and based on the context from documents " + str(vector_context))
        print('------query\n', query, type(query))
        database_context = query_database(query)

    

    answer = create_final_answer(
        question=question,
        route=route,
        vector_context=vector_context,
        database_context=database_context,
    )

    sources = sorted({item["source"] for item in vector_context})
    return {"answer": answer, "sources": sources}
