import base64
from typing import ClassVar

from javaobj import JavaClass, JavaObject, JavaString, dumps, loads
from javaobj.constants import ClassDescFlags


class _JavaNumber(JavaObject):
    value: int | float


class OperationResponse:
    # Константы кодов
    SUCCEED = 0
    ALREADY_LOGGED = 1
    NOT_LOGGED = 2
    NO_USER_INCORRECT_PASSWORD = 3
    INCORRECT_RESPONSE = 4
    UNDEFINED_ERROR = 5
    INCORRECT_SESSION = 6
    NO_MONEY = 7
    ENCODING_ERROR = 8
    ALREADY_INITIATED = 9
    NULL_ARGUMENT = 10
    CONNECTION_ERROR = 11

    NOT_LOGGED_RESPONSE: ClassVar["OperationResponse"]
    INCORRECT_SESSION_RESPONSE: ClassVar["OperationResponse"]
    CONNECTION_ERROR_RESPONSE: ClassVar["OperationResponse"]

    def __init__(self, code: int, body: object = None):
        self.code = code
        self.body = body

    def to_result_string(self) -> str:
        if self.body is None:
            return str(self.code)
        if isinstance(self.body, OperationResponse):
            return f"{self.code}|3|{self.body.to_result_string()}"
        if isinstance(self.body, str):
            return f"{self.code}|1|{self.body}"
        return f"{self.code}|2|{self._response_to_string(self.body)}"

    @classmethod
    def from_string(cls, string: str) -> "OperationResponse":
        try:
            code_text, separator, rest = string.partition("|")
            code = int(code_text)
            if separator:
                return cls(code, cls._parse_body(rest))
            if code < 0:
                raise ValueError("Invalid response code")
            return cls(code)
        except (ValueError, RuntimeError):
            return cls(cls.UNDEFINED_ERROR, string)

    @classmethod
    def _parse_body(cls, rest: str) -> object:
        mode, body = rest.split("|", 1)
        if mode == "1":
            return body
        if mode == "2":
            return cls._response_from_string(body)
        if mode == "3":
            return cls.from_string(body)
        raise ValueError("Unknown response mode")

    @classmethod
    def code_to_error_message(cls, code: int) -> str:
        messages = {
            cls.SUCCEED: "SUCCEED",
            cls.ALREADY_LOGGED: "ALREADY LOGGED OR REGISTERED",
            cls.NOT_LOGGED: "NOT LOGGED",
            cls.NO_USER_INCORRECT_PASSWORD: "INCORRECT PASSWORD OR NO SUCH USER",
            cls.INCORRECT_RESPONSE: "INCORRECT RESPONCE",
            cls.UNDEFINED_ERROR: "UNDEFINED ERROR",
            cls.INCORRECT_SESSION: "INCORRECT SESSION NUMBER",
            cls.NO_MONEY: "NOT ENOUGH MONEYS ON BALANCE",
            cls.ENCODING_ERROR: "ENCODING CANNOT BE MADE",
            cls.ALREADY_INITIATED: "ACCOUNT WAS ALREADY INITIATED",
            cls.NULL_ARGUMENT: "Null argument is prohibited",
            cls.CONNECTION_ERROR: "No connection to server",
        }
        return messages.get(code, f"CODE_{code}")

    def __str__(self) -> str:
        sb = self.code_to_error_message(self.code)
        if self.body is not None:
            sb += f"[{str(self.body)}]"
        return sb

    @staticmethod
    def _response_to_string(obj: object) -> str:
        # Идентификаторы классов Java из serialver для формата ObjectOutputStream.
        number = JavaClass()
        number.name = "java.lang.Number"
        number.serialVersionUID = -8742448824652078965
        number.flags = ClassDescFlags.SC_SERIALIZABLE

        desc = JavaClass()
        desc.superclass = number
        desc.flags = ClassDescFlags.SC_SERIALIZABLE
        desc.fields_names = ["value"]
        if isinstance(obj, float):
            desc.name = "java.lang.Double"
            desc.serialVersionUID = -9172774392245257468
            desc.fields_types = [JavaString("D")]
        elif isinstance(obj, int):
            desc.name = "java.lang.Long"
            desc.serialVersionUID = 4290774380558885855
            desc.fields_types = [JavaString("J")]
        else:
            raise RuntimeError("Expected a session number or balance")

        value = _JavaNumber()
        value.classdesc = desc
        value.value = obj
        return base64.b64encode(dumps(value)).decode("ascii")

    @staticmethod
    def _response_from_string(string: str) -> int | float:
        try:
            value = loads(base64.b64decode(string, validate=True)).value
        except Exception as exc:
            raise RuntimeError("Invalid Java response") from exc
        if not isinstance(value, (int, float)):
            raise ValueError("Expected a session number or balance")
        return value


OperationResponse.NOT_LOGGED_RESPONSE = OperationResponse(OperationResponse.NOT_LOGGED)
OperationResponse.INCORRECT_SESSION_RESPONSE = OperationResponse(
    OperationResponse.INCORRECT_SESSION
)
OperationResponse.CONNECTION_ERROR_RESPONSE = OperationResponse(
    OperationResponse.CONNECTION_ERROR
)
