from unittest.mock import Mock

from javaobj import JavaClass, JavaObject
from ru.hse.client.Client import Client

# Класс импортируется из tests и клиентских приложений.
Client

# Поля, которые читает JavaObjectMarshaller в javaobj-py3.
JavaObject().classdesc
JavaClass().name
JavaClass().serialVersionUID
JavaClass().flags
JavaClass().superclass
JavaClass().fields_names
JavaClass().fields_types

# Настройки unittest.mock, которые читаются при вызове мока.
Mock.return_value
Mock.side_effect
