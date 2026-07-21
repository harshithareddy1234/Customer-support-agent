.PHONY: setup seed index api ui test

setup:
	python -m pip install -r requirements.txt

seed:
	python -m scripts.seed_database

index:
	python -m scripts.index_documents

api:
	uvicorn app.main:app --reload

ui:
	streamlit run streamlit_app.py

test:
	python -m pytest -q
