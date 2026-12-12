.PHONY: up down migrate test logs openapi

up:
	docker compose up --build -d

down:
	docker compose down

migrate:
	docker compose run --rm migrate

test:
	uv run pytest

logs:
	docker compose logs -f

openapi:
	OPENAI_API_KEY=test uv run python -m scripts.generate_openapi > openapi.json
