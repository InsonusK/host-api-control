pip-install:
	pip install -r requirements.txt

start:
	uvicorn app.main:app --reload --host 0.0.0.0 --port 8000