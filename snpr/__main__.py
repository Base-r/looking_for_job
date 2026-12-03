import sys
from tomllib import TOMLDecodeError

from .cli import main

if __name__ == "__main__":
    try:
        sys.exit(main())
    except TOMLDecodeError as ex:
        print(f"Опечатка в настройках snpr/config.local.toml: {ex}")
        print("Чаще всего не закрыта кавычка или скобка, либо пропущена запятая в списке.")
        sys.exit(2)
