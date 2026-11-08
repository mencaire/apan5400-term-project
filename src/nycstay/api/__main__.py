"""Run the app with `python -m nycstay.api` (or `make serve`)."""

from nycstay.api.app import create_app
from nycstay.api.repository import MongoRepository, postgres_status
from nycstay.load.mongo import get_db


def main(port: int = 5000) -> None:
    app = create_app(MongoRepository(get_db()), status=postgres_status)
    app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False)


if __name__ == "__main__":
    main()
