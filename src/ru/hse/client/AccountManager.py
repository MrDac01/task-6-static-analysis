from collections import deque
from threading import Lock

from ru.hse.Account import Account
from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationException import OperationException
from ru.hse.OperationResponse import OperationResponse


class AccountManager:
    def __init__(
        self, serv: IAuthorizationSource, server_accounts_data: IAccountDataSource
    ):
        self.exceptions_list: deque[OperationException] = deque()
        self.accounts_lock = Lock()
        self.exceptions_lock = Lock()
        self.active_accounts: dict[str, Account] = {}
        self.init(serv, server_accounts_data)

    @staticmethod
    def get_encoded_password(password: str | None = None) -> str | None:
        return f"encoded_{password}" if password else None

    def init(
        self, auth_source: IAuthorizationSource, data_source: IAccountDataSource
    ) -> None:
        if hasattr(self, "server_auth_data"):
            raise OperationException(
                OperationResponse(OperationResponse.ALREADY_INITIATED)
            )
        if auth_source is None or data_source is None:
            raise OperationException(OperationResponse(OperationResponse.NULL_ARGUMENT))
        self.server_auth_data = auth_source
        self.server_accounts_data = data_source

    def register(self, login: str, password: str) -> Account | None:
        encoded = self.get_encoded_password(password)
        if not login or encoded is None:
            self.register_exception(
                OperationException(OperationResponse(OperationResponse.NULL_ARGUMENT))
            )
            return None

        with self.accounts_lock:
            if login in self.active_accounts:
                self.register_exception(
                    OperationException(
                        OperationResponse(OperationResponse.ALREADY_INITIATED)
                    )
                )
                return None
            return self._save_account(login, self.call_register(login, encoded))

    def login(self, login: str, password: str) -> Account | None:
        encoded = self.get_encoded_password(password)
        if not login or encoded is None:
            self.register_exception(
                OperationException(OperationResponse(OperationResponse.NULL_ARGUMENT))
            )
            return None

        with self.accounts_lock:
            active = self.active_accounts.get(login)
            if active is not None:
                error = OperationResponse(
                    OperationResponse.ALREADY_LOGGED, active.active_session
                )
                self.register_exception(OperationException(error))
                return None
            return self._save_account(login, self.call_login(login, encoded))

    def _save_account(self, login: str, response: OperationResponse) -> Account | None:
        if response.code != OperationResponse.SUCCEED:
            self.register_exception(OperationException(response))
            return None
        account = response.body
        if not isinstance(account, Account):
            error = OperationResponse(OperationResponse.INCORRECT_RESPONSE, response)
            self.register_exception(OperationException(error))
            return None
        self.active_accounts[login] = account
        return account

    def _session_response(
        self, login: str, response: OperationResponse
    ) -> OperationResponse:
        if response.code == OperationResponse.SUCCEED and type(response.body) is int:
            account = Account(login)
            account.active_session = response.body
            account.init_data_storage(self.server_accounts_data)
            return OperationResponse(OperationResponse.SUCCEED, account)
        if response.code in (
            OperationResponse.CONNECTION_ERROR,
            OperationResponse.UNDEFINED_ERROR,
        ):
            return response
        return OperationResponse(OperationResponse.INCORRECT_RESPONSE, response)

    def call_register(self, login: str, password: str) -> OperationResponse:
        response = self.server_auth_data.register(login, password)
        if response.code == OperationResponse.ALREADY_INITIATED:
            return response
        return self._session_response(login, response)

    def call_login(self, login: str, password: str) -> OperationResponse:
        response = self.server_auth_data.login(login, password)
        if response.code in (
            OperationResponse.NO_USER_INCORRECT_PASSWORD,
            OperationResponse.ALREADY_LOGGED,
        ):
            return response
        return self._session_response(login, response)

    def call_logout(self, account: Account) -> OperationResponse:
        session = account.get_active_session()
        if session is None:
            return OperationResponse(OperationResponse.NOT_LOGGED)
        response = self.server_auth_data.logout(account.get_login(), session)
        if response.code in (
            OperationResponse.SUCCEED,
            OperationResponse.CONNECTION_ERROR,
            OperationResponse.UNDEFINED_ERROR,
            OperationResponse.NOT_LOGGED,
            OperationResponse.INCORRECT_SESSION,
        ):
            return response
        return OperationResponse(OperationResponse.INCORRECT_RESPONSE, response)

    def logout(self, account: Account | None) -> bool:
        if account is None or not account.get_login():
            self.register_exception(
                OperationException(OperationResponse(OperationResponse.NULL_ARGUMENT))
            )
            return False
        active = self.active_accounts.get(account.get_login())
        if active is None:
            self.register_exception(
                OperationException(OperationResponse.NOT_LOGGED_RESPONSE)
            )
            return False
        response = self.call_logout(active)
        if response.code != OperationResponse.SUCCEED:
            self.register_exception(OperationException(response))
            return False
        del self.active_accounts[account.get_login()]
        return True

    def register_exception(self, exception: OperationException) -> None:
        with self.exceptions_lock:
            self.exceptions_list.append(exception)

    def get_exceptions(self) -> list[OperationException]:
        with self.exceptions_lock:
            return list(self.exceptions_list)
