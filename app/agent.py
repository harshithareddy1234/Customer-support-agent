from app.database import query_database
from app.llm import classify_question, create_final_answer, generate_sql_query, resolve_question_with_memory
from app.vector_db import search_documents
from app.session import get_or_create


def answer_question(question, session_id):
    session = get_or_create(session_id)
    messages = session["messages"]
    resolved_question = resolve_question_with_memory(
        question=question,
        messages=messages,
    )
    print("Original question:", question)
    print("Resolved question:", resolved_question)

    # Store the original user message
    messages.append({
        "role": "user",
        "content": question
    })

    route_data = classify_question(resolved_question)
    print('----route\n', route_data)
    route = route_data["route"]
    sentiment = route_data["sentiment"]
    urgency = route_data["urgency"]
    
    if sentiment == "negative":
        session["negative_sentiment_count"] += 1
    if session["negative_sentiment_count"] >= 3:
        return "We apologize for the inconvenience. It seems you are facing multiple issues. Please contact our support team directly at Customer Care number: 1-800-123-4567 or email us at support@example.com"
    if urgency == "high":
        return "We understand the urgency of your request. Please contact our support team directly at Customer Care number: 1-800-123-4567 or email us at support@example.com"
    vector_context = []
    database_context = {}
    if route == "vector":
        vector_context = search_documents(resolved_question)

    elif route == "database":
        query = generate_sql_query(question)
        print('------query\n', query, type(query))
        database_context = query_database(query)

    elif route == "mixed":
        vector_context = search_documents(resolved_question)
        print('------vector_context\n', vector_context, type(vector_context))
        query = generate_sql_query(resolved_question + "and based on the context from documents " + str(vector_context))
        print('------query\n', query, type(query))
        database_context = query_database(query)

    

    answer = create_final_answer(
        question=question,
        route=route,
        vector_context=vector_context,
        database_context=database_context,
    )
    messages.append({
        "role": "assistant",
        "content": answer
    })

    sources = sorted({item["source"] for item in vector_context})
    return {"answer": answer, "sources": sources, "session_id": session_id}
