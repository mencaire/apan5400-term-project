"""Run the API (and the built web page) with `python -m nycstay.api` or `make serve`."""

import uvicorn

from nycstay.api.main import create_app
from nycstay.api.repository import MongoRepository, get_api_db, postgres_status
from nycstay.config import API_HOST, API_PORT


def main() -> None:
    app = create_app(MongoRepository(get_api_db()), status=postgres_status)
    uvicorn.run(app, host=API_HOST, port=API_PORT)


if __name__ == "__main__":
    main()
