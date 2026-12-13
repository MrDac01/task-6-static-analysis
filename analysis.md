# Домашнее задание 6. Статический анализ и CI

## Результаты проверок

В исходном `AccountManager.py` строка 97 начиналась с первого столбца. Из-за этого `call_register` оказался вне класса, а отступ следующего метода на строке 117 стал недопустимым. При сборке тестов четыре модуля не импортировались. Bandit пропустил весь файл.

Чтобы увидеть ошибки в самом менеджере, я повторил анализ на копии, где исправил только отступ `call_register`. Поэтому во втором столбце с результатами у Flake8 и Bandit замечаний больше.

| Проверка | Исходный проект | После правки отступа | Итог |
|---|---:|---:|---:|
| Black | 12 файлов требуют правки, 1 не разобран | 13 требуют правки | 18 без изменений |
| Flake8 без CCR001 | 56 | 84 | 0 |
| CCR001, порог 7 | 4 | 4 | 0 |
| Pyrefly | 39 ошибок, 1 предупреждение | 18 ошибок, 1 предупреждение | 0 |
| Vulture, src | 38 замечаний и ошибка разбора | 34 | 0 с белым списком |
| Bandit, src | 12, пропущен 1 файл | 16 | 0, пропусков нет |

В итоговом запуске Black проверяет также новую фикстуру в `conftest.py` и `vulture_whitelist.py`. В pytest прошёл 71 случай, включая два с Java-сервером. Список тестовых методов и значения параметризации сохранены.

## 1. Black и 2. Flake8

Black привёл к одному виду кавычки, отступы, переносы выражений, запятые и пустые строки. В `IAccountDataSource.py` и `OperationException.py` изменилось только форматирование. Настройка `max-line-length = 88` в `.flake8` согласует предел E501 со стандартной шириной Black. Других настроек в файле нет. Правило CCR001 исключено только из первого запуска Flake8, его проверяет следующая команда.

После восстановления отступа Flake8 нашёл 58 длинных строк (E501), 7 файлов без перевода строки в конце (W292) и по одному E203, E225, E303, E305 и W293. Лишний пробел в срезе исчез вместе с ручным расчётом индексов. Пропущенный пробел перед `|` был в перечне кодов ответа. Остальные замечания касались пустых строк и пробелов.

Из 11 лишних импортов F401 в `Account` был `string`, в `AccountManager` оставались `atexit`, `threading`, `collections` и `Dict`, в `ApiClient` — `closing` и `urlencode`. В `OperationResponse` не использовались `Optional`, `Union`, `javaobj` и `JavaInt`. Удалены эти импорты и повторный импорт `Lock` (F811).

Оба F821 влияли на выполнение. Конструктор `Account` обращался к необъявленному `random`. В `ApiClient.withdraw` проверка несуществующего `timeout` после успешного запроса приводила к ошибке вместо возврата баланса. Удалены генерация неиспользуемого ключа и ветка с `time.sleep("5")`. Ограничение ожидания теперь передаётся самому HTTP-клиенту.

## 3. Когнитивная сложность

| Метод | До | После |
|---|---:|---:|
| `Account.withdraw` | 11 | 5 |
| `Account.deposit` | 8 | 2 |
| `Account.get_balance` | 9 | 3 |
| `OperationResponse.from_string` | 8 | 3 |

В трёх операциях со счётом повторялись одни и те же проверки ответа. Теперь `_balance_response` обрабатывает ошибки соединения, отсутствие входа, неопределённую ошибку и успешный ответ с балансом типа `float`. При неверном теле он возвращает `INCORRECT_RESPONSE` с исходным ответом. Для `withdraw` отдельно проверяется остаток при `NO_MONEY`. Обработка `INCORRECT_SESSION` осталась в снятии и запросе баланса.

В `from_string` первый разделитель отделяет код. Метод `_parse_body` читает режим и остаток строки. Например, в `0|1|a|b` тело равно `a|b`. Режим 2 передаёт число, режим 3 содержит вложенный ответ. При ошибке разбора возвращается `UNDEFINED_ERROR` с исходной строкой. Пустой обработчик исключений удалён. Сложность новых методов равна 5 и 3 соответственно. Значения рассчитаны функцией `get_cognitive_complexity` из той же библиотеки, которую вызывает плагин Flake8.

## 4. Pyrefly

Файл `pyrefly.toml` из архива оставлен без изменений. После правки отступа исчезли 6 сообщений `parse-error`, 17 сообщений `missing-attribute` и 4 сообщения `bad-return`. Теперь анализатор видит методы класса и их сигнатуры, поэтому обнаружились ошибки передачи аргументов и обращения к списку исключений.

| Диагностика после правки отступа | Причина и исправление |
|---|---|
| `unknown-name` × 2, `unsupported-operation` | Кроме обращений к `random` и `timeout`, код записывал строки в список, выведенный как `list[None]`. Список нигде не читался, его создание удалено. |
| `not-callable`, `bad-function-definition` | Метод `__str__` вызывал строку как функцию. Теперь он возвращает её. Удалён неиспользуемый `helper_function` без параметра `self`. |
| `bad-argument-type` × 4 | Два вызова получали пароль типа `str \| None`. Перед регистрацией и входом проверяется результат кодирования. При выходе номер сессии читается один раз и проверяется на `None`. Четвёртая ошибка возникала при передаче строки в `sleep`. |
| `bad-argument-count` × 2, `missing-argument`, `unexpected-keyword` × 2 | В конструктор `OperationException` передавались два аргумента либо именованные `code` и `body`. Теперь он получает один объект `OperationResponse`. Для неизвестного кода исходный ответ помещается в тело `INCORRECT_RESPONSE`. |
| `bad-override-param-name` | Параметр `deposit` приведён к имени `balance` из интерфейса. В JSON сервер по-прежнему получает поле `amount`. |
| `bad-index` × 3 | `Client` выбирает срез новых исключений после регистрации, входа и выхода. Метод `get_exceptions` возвращает копию списка. Аннотация `list[OperationException]` допускает срезы, в отличие от `Collection`. |
| Предупреждение `untyped-import` | Для установленного `requests` добавлены описания типов `types-requests` в зависимости анализаторов. |

Тип сессии в `Account` теперь допускает целое число и отсутствие значения. Словарь активных аккаунтов и очередь исключений типизированы. В `_session_response` проверяется тип номера, в `_save_account` проверяется объект счёта перед помещением в словарь. Ошибку повторной регистрации `ALREADY_INITIATED` получает вызывающий код. Раньше она попадала в ветку с неверным вызовом конструктора исключения.

## 5. Vulture

При первом запуске Vulture не разобрал `AccountManager.py` и пометил `Account`, `get_login`, `get_active_session` и `init_data_storage` как неиспользуемые. После восстановления отступа стали видны их вызовы. Эти методы сохранены.

Из `deposit` удалён второй `return` после возврата ошибки. Из `OperationResponse` удалены ветка `elif False`, функция с ответом 42 и недостижимый `print`. У восьми заготовленных ответов не было ни одного чтения. Vulture отмечал каждый дважды, при объявлении и присваивании. Оставлены три используемых экземпляра для `NOT_LOGGED`, `INCORRECT_SESSION` и `CONNECTION_ERROR`, их тип обозначен через `ClassVar`.

Метод `get_account_manager` не вызывался даже из тестов. Методы `ping_server` и `ping` тоже нигде не вызывались, параметр `retry_count` не читался. Удалены эти методы и неиспользуемое объявление `ping` в интерфейсе авторизации. Регистрация, вход и выход не используют системную команду ping.

Без белого списка в итоговом `src` остаётся 14 сообщений. Класс `Client` импортируют тесты за пределами проверяемой папки. Остальные 13 относятся к полям `classdesc`, `name`, `serialVersionUID`, `flags`, `superclass`, `fields_names` и `fields_types`. Их читает сериализатор `JavaObjectMarshaller` из зависимости `javaobj-py3`. Ссылки на класс и эти поля перечислены в `vulture_whitelist.py`.

## 6. Bandit

После восстановления отступа Bandit проверил весь `src` и выдал 16 замечаний.

| Правило | Количество | Исправление |
|---|---:|---|
| B101 | 3 | Вызовы сервера полагались на `assert`. В `init` оба источника проверяются до присваивания. При отсутствии источника конструктор выбрасывает `OperationException`. Повторная инициализация запрещена. Проверки сохраняются при запуске Python с оптимизацией. |
| B107 | 1 | Пустая строка была значением пароля по умолчанию. Теперь отсутствие аргумента обозначено `None`. Пустые данные, как и прежде, приводят к `NULL_ARGUMENT` при входе и регистрации. |
| B113 | 6 | Общий метод `_post` передаёт `timeout=10` во все шесть запросов. Это ограничивает ожидание соединения и чтения. Параметр `json` задаёт тип содержимого. Обрабатываются ошибки Requests. |
| B311 | 1 | Из хеша логина создавался псевдослучайный ключ. Его не использовали ни для авторизации, ни для запросов. Удалено всё вычисление. |
| B403 | 1 | Код записывал данные через `pickle.dumps`, но читал их как сериализованный Java-объект. Теперь оба направления используют `javaobj-py3`. Номер сессии записывается как `Long`, баланс как `Double`. Идентификаторы классов получены через `serialver`. Поле `value` описано в `_JavaNumber`. |
| B404 и B602 | 1 и 2 | Обе неиспользуемые команды ping подставляли имя хоста в команду оболочки. Вместе с ними удалён импорт `subprocess` из клиента. |
| B501 | 1 | При пополнении счёта был задан `verify=False`. Удалён этот аргумент, теперь при HTTPS используется стандартная проверка сертификата. |

Для `src` действует обычный `bandit -r src` без исключений и фильтра по уровню.

## Проверка tests

**Vulture.** Из 117 сообщений 28 приходились на `encoded_password`, 3 на `encodedIncorrect`, одно на `manager`. Значения этих переменных не участвовали в проверках. Ещё одно замечание выявило опечатку в `activeSession`. Тест записывал значение в новое поле, хотя клиент читает `active_session`. Удалены также лишние импорты, неиспользуемые суммы, повторные настройки одного и того же ответа и строки, которые вычислялись рядом с вызовом, но не выводились при ошибке.

Фикстуру `server_for_tests` вызывал сам pytest через `autouse`. Теперь оба системных теста явно запрашивают её и используют полученный URL. Из исходных 78 записей `return_value` три дублировали настройку до вызова мока. Остальные 75 и все 5 записей `side_effect` читает `unittest.mock`. Например, `side_effect` задаёт последовательность ответов при повторном входе. Для этих двух атрибутов в белом списке указаны `Mock.return_value` и `Mock.side_effect`.

**Bandit.** В исходных тестах было 182 сообщения. Из них 142 раза сработало B101 на проверках pytest. Убирать эти проверки нельзя. В `bandit-tests.yaml` исключение для B101 ограничено файлами `*/ru/hse/client/Test*.py`. Конфигурация передаётся только при проверке тестов.

Все 33 сообщения B105 относились к учебным строкам `somePassword` и `wrongPassword`. Общий пароль вынесен в фикстуру `correct_password`, неверное значение передаётся прямо в тесте отказа во входе. Два B311 относились к суффиксам логинов. При выборе из 2001 числа могли повторяться имена. Теперь суффикс даёт `uuid4`, а длина логина укладывается в 50 символов поля базы.

В запуске сервера действительно требовались правки. По B607 путь к Java определяется через `shutil.which` и приводится к абсолютному. Два пустых обработчика B110 скрывали ошибки остановки. Теперь блок `finally` отправляет серверу `stop`, а при превышении пяти секунд завершает процесс и ждёт его остановки. В четырёх тестах операций со счётом вместо перехвата исключения с пустым телом используется `pytest.raises`. Тест обнаружит и отсутствие ожидаемого исключения.

Два точечных исключения остались в `TestServerClientSystem.py`. B404 относится к импорту `subprocess`, B603 к `Popen`. Системному тесту нужен отдельный процесс Java. Путь к JAR задан относительно проекта, порт выбирает ОС, аргументы передаются списком без оболочки. При заданном `SERVER_URL` процесс вообще не создаётся. Контрольный запуск `bandit -r tests --ignore-nosec` без конфигурации показывает 145 проверок B101 и эти два предупреждения. Других сообщений нет.

## Системные тесты и запуск в GitHub Actions

При первом локальном запуске на порту 7000 уже отвечал другой процесс. Вместо ответа сервера приходил HTTP 403. Теперь фикстура получает свободный порт, передаёт его в `HomeTask04Java.jar` и запускает сервер во временном каталоге. База каждого запуска создаётся заново. На чистой базе первый номер сессии равен 0. Прежняя проверка истинности отвергала его. Клиент проверяет отсутствие сессии через `is None`, а тесты требуют целое неотрицательное значение и успешный выход.

При [первом запуске в GitHub Actions](https://github.com/MrDac01/task-6-static-analysis/actions/runs/49155527352) все анализаторы завершились с кодом 0, но два системных теста получили HTTP 404 на `/register`. В конструкторе `ApiServer` вызов `Javalin.start` идёт раньше регистрации маршрутов. Поэтому соединение с портом ещё не означает, что готов обработчик. Теперь фикстура отправляет на `/register` пустой JSON-объект и ждёт HTTP 200 с ответом, начинающимся на `2|1|`. Так сервер отклоняет запрос без логина и пароля до обращения к базе. На ожидание отведено 12 секунд. Сами операции тестов выполняются без повторов.

В `.github/workflows/static-analysis.yml` один job для `push` и `pull_request`. Используются Python 3.12 и Java 21. Версии инструментов закреплены в `requirements-ci.txt`, зависимости приложения остались в `requirements.txt`. Команды выполняются по очереди. Режим `pipefail` не даёт `tee` скрыть ошибку анализатора. На отдельной копии с нарушенным форматированием Black вернул 1, Flake8 не запускался. После успешного прогона GitHub Actions публикует `report.md` в сводке и сохраняет в артефакте `static-analysis-report`.

## Вывод до и после исправлений

В исходном выводе ниже оставлены диагностические строки и примеры повторяющихся сообщений. Абсолютные пути сокращены до относительных. Итоговый блок содержит локальный запуск тех же команд, что выполняет workflow.

<details>
<summary>Исходный проект</summary>

```text
$ black --check --diff src tests
-class ApiClient (IAccountDataSource, IAuthorizationSource):
+class ApiClient(IAccountDataSource, IAuthorizationSource):
error: cannot format src/ru/hse/client/AccountManager.py: cannot use --safe with this file; failed to parse source file AST: unindent does not match any outer indentation level (<unknown>, line 117)
12 files would be reformatted, 3 files would be left unchanged, 1 file would fail to reformat.

$ flake8 src --extend-ignore=CCR001
src/ru/hse/Account.py:1:1: F401 'string' imported but unused
src/ru/hse/Account.py:15:13: F821 undefined name 'random'
src/ru/hse/client/ApiClient.py:31:16: F821 undefined name 'timeout'
src/ru/hse/OperationResponse.py:69:82: E203 whitespace before ':'
src/ru/hse/client/ApiClient.py:41:5: E303 too many blank lines (2)
src/ru/hse/OperationResponse.py:130:1: E305 expected 2 blank lines after class or function definition, found 1
src/ru/hse/Account.py:31:80: E501 line too long (81 > 79 characters)
src/ru/hse/client/AccountManager.py:117:75: E999 IndentationError: unindent does not match any outer indentation level
src/ru/hse/Account.py:91:37: W292 no newline at end of file
src/ru/hse/client/ApiClient.py:95:1: W293 blank line contains whitespace

$ flake8 src --max-cognitive-complexity=7 --select=CCR001
src/ru/hse/Account.py:25:5: CCR001 Cognitive complexity is too high (11 > 7)
src/ru/hse/Account.py:49:5: CCR001 Cognitive complexity is too high (8 > 7)
src/ru/hse/Account.py:69:5: CCR001 Cognitive complexity is too high (9 > 7)
src/ru/hse/OperationResponse.py:56:5: CCR001 Cognitive complexity is too high (8 > 7)

$ pyrefly check
ERROR Could not find name `random` [unknown-name]
ERROR Cannot set item in `list[None]` [unsupported-operation]
ERROR Expected a callable, got `str` [not-callable]
ERROR Instance method `helper_function` must accept the instance as its first positional parameter [bad-function-definition]
ERROR Object of class `AccountManager` has no attribute `register_exception` [missing-attribute]
ERROR Expected 1 positional argument, got 2 in function `ru.hse.OperationException.OperationException.__init__` [bad-argument-count]
ERROR Function declared to return `OperationResponse`, but one or more paths are missing an explicit `return` [bad-return]
ERROR Parse error: unindent does not match any outer indentation level [parse-error]
ERROR Missing argument `resp` in function `ru.hse.OperationException.OperationException.__init__` [missing-argument]
ERROR Unexpected keyword argument `code` in function `ru.hse.OperationException.OperationException.__init__` [unexpected-keyword]
 WARN Cannot find type stubs for module `requests` [untyped-import]
ERROR Argument `Literal['5']` is not assignable to parameter `seconds` with type `SupportsIndex | float` in function `time.sleep` [bad-argument-type]
ERROR Class member `ApiClient.deposit` overrides parent class `IAccountDataSource` in an inconsistent manner [bad-override-param-name]
 INFO 39 errors (1 warning)

$ vulture src
src/ru/hse/client/AccountManager.py:117: unindent does not match any outer indentation level at "def call_login(self, login: str, password: str) -> OperationResponse:"
src/ru/hse/Account.py:2: unused import 'Optional' (90% confidence)
src/ru/hse/Account.py:8: unused class 'Account' (60% confidence)
src/ru/hse/Account.py:19: unused method 'get_login' (60% confidence)
src/ru/hse/Account.py:22: unused method 'get_active_session' (60% confidence)
src/ru/hse/Account.py:60: unreachable code after 'return' (100% confidence)
src/ru/hse/Account.py:90: unused method 'init_data_storage' (60% confidence)
src/ru/hse/client/ApiClient.py:1: unused import 'closing' (90% confidence)
src/ru/hse/client/ApiClient.py:2: unused import 'urlencode' (90% confidence)
src/ru/hse/client/ApiClient.py:93: unused method 'ping_server' (60% confidence)
src/ru/hse/client/ApiClient.py:96: unused method 'ping' (60% confidence)
src/ru/hse/client/ApiClient.py:96: unused variable 'retry_count' (100% confidence)
src/ru/hse/client/Client.py:7: unused class 'Client' (60% confidence)
src/ru/hse/client/Client.py:16: unused method 'get_account_manager' (60% confidence)
src/ru/hse/OperationResponse.py:3: unused import 'Union' (90% confidence)
src/ru/hse/OperationResponse.py:5: unused import 'javaobj' (90% confidence)
src/ru/hse/OperationResponse.py:9: unused import 'JavaInt' (90% confidence)
src/ru/hse/OperationResponse.py:28: unused variable 'ACCOUNT_MANAGER_RESPONSE' (60% confidence)
src/ru/hse/OperationResponse.py:29: unused variable 'NO_USER_INCORRECT_PASSWORD_RESPONSE' (60% confidence)
src/ru/hse/OperationResponse.py:30: unused variable 'UNDEFINED_ERROR_RESPONSE' (60% confidence)
src/ru/hse/OperationResponse.py:33: unused variable 'SUCCEED_RESPONSE' (60% confidence)
src/ru/hse/OperationResponse.py:34: unused variable 'NO_MONEY_RESPONSE' (60% confidence)
src/ru/hse/OperationResponse.py:35: unused variable 'ENCODING_ERROR_RESPONSE' (60% confidence)
src/ru/hse/OperationResponse.py:36: unused variable 'ALREADY_INITIATED_RESPONSE' (60% confidence)
src/ru/hse/OperationResponse.py:37: unused variable 'NULL_ARGUMENT_EXCEPTION' (60% confidence)
src/ru/hse/OperationResponse.py:70: unsatisfiable 'if' condition (100% confidence)
src/ru/hse/OperationResponse.py:114: unused function 'helper_function' (60% confidence)
src/ru/hse/OperationResponse.py:130: unused attribute 'ACCOUNT_MANAGER_RESPONSE' (60% confidence)
src/ru/hse/OperationResponse.py:131: unused attribute 'NO_USER_INCORRECT_PASSWORD_RESPONSE' (60% confidence)
src/ru/hse/OperationResponse.py:132: unused attribute 'UNDEFINED_ERROR_RESPONSE' (60% confidence)
src/ru/hse/OperationResponse.py:135: unused attribute 'SUCCEED_RESPONSE' (60% confidence)
src/ru/hse/OperationResponse.py:136: unused attribute 'NO_MONEY_RESPONSE' (60% confidence)
src/ru/hse/OperationResponse.py:137: unused attribute 'ENCODING_ERROR_RESPONSE' (60% confidence)
src/ru/hse/OperationResponse.py:138: unused attribute 'ALREADY_INITIATED_RESPONSE' (60% confidence)
src/ru/hse/OperationResponse.py:139: unused attribute 'NULL_ARGUMENT_EXCEPTION' (60% confidence)

$ bandit -r src
>> Issue: [B311:blacklist] Standard pseudo-random generators are not suitable for security/cryptographic purposes.
   Location: src/ru/hse/Account.py:15:12
>> Issue: [B403:blacklist] Consider possible security implications associated with pickle module.
   Location: src/ru/hse/OperationResponse.py:2:0
>> Issue: [B404:blacklist] Consider possible security implications associated with the subprocess module.
   Location: src/ru/hse/client/ApiClient.py:4:0
>> Issue: [B113:request_without_timeout] Call to requests without timeout
   Location: src/ru/hse/client/ApiClient.py:25:23
>> Issue: [B501:request_with_no_cert_validation] Call to requests with verify=False disabling SSL certificate checks, security issue.
   Location: src/ru/hse/client/ApiClient.py:53:23
>> Issue: [B602:subprocess_popen_with_shell_equals_true] subprocess call with shell=True identified, security issue.
   Location: src/ru/hse/client/ApiClient.py:94:15
Files skipped (1):
	src/ru/hse/client/AccountManager.py (syntax error while parsing AST from file)

$ vulture tests
tests/ru/hse/client/TestServerClientSystem.py:24: unused method 'server_for_tests' (60% confidence)
tests/ru/hse/client/TestServerlessAccountManagerAuth.py:21: unused variable 'encoded_password' (60% confidence)
tests/ru/hse/client/TestServerlessAccountManagerAuth.py:26: unused attribute 'return_value' (60% confidence)
tests/ru/hse/client/TestServerlessAccountManagerAuth.py:43: unused variable 'encodedIncorrect' (60% confidence)
tests/ru/hse/client/TestServerlessAccountManagerAuth.py:105: unused attribute 'side_effect' (60% confidence)
tests/ru/hse/client/TestServerlessAccountManagerAuth.py:212: unused variable 'manager' (60% confidence)
tests/ru/hse/client/TestServerlessClientIntegrationAuth.py:148: unused attribute 'activeSession' (60% confidence)

$ bandit -r tests
>> Issue: [B404:blacklist] Consider possible security implications associated with the subprocess module.
   Location: tests/ru/hse/client/TestServerClientSystem.py:5:0
>> Issue: [B607:start_process_with_partial_path] Starting a process with a partial executable path
   Location: tests/ru/hse/client/TestServerClientSystem.py:35:18
>> Issue: [B603:subprocess_without_shell_equals_true] subprocess call - check for execution of untrusted input.
   Location: tests/ru/hse/client/TestServerClientSystem.py:35:18
>> Issue: [B110:try_except_pass] Try, Except, Pass detected.
   Location: tests/ru/hse/client/TestServerClientSystem.py:53:8
>> Issue: [B311:blacklist] Standard pseudo-random generators are not suitable for security/cryptographic purposes.
   Location: tests/ru/hse/client/TestServerClientSystem.py:73:21
>> Issue: [B101:assert_used] Use of assert detected. The enclosed code will be removed when compiling to optimised byte code.
   Location: tests/ru/hse/client/TestServerClientSystem.py:80:8
>> Issue: [B105:hardcoded_password_string] Possible hardcoded password: 'somePassword'
   Location: tests/ru/hse/client/TestServerlessAccountManagerAuth.py:20:27
Files skipped (0):

$ python -m pytest -q
E   IndentationError: unindent does not match any outer indentation level
ERROR tests/ru/hse/client/TestServerClientSystem.py
ERROR tests/ru/hse/client/TestServerlessAccountManagerAuth.py
ERROR tests/ru/hse/client/TestServerlessClientIntegrationAuth.py
ERROR tests/ru/hse/client/TestServerlessClientIntegrationData.py
!!!!!!!!!!!!!!!!!!! Interrupted: 4 errors during collection !!!!!!!!!!!!!!!!!!!!
4 errors in 0.19s
```

</details>

<details>
<summary>После восстановления отступа в AccountManager.py</summary>

```text
$ flake8 src --extend-ignore=CCR001
src/ru/hse/client/AccountManager.py:1:1: F401 'atexit' imported but unused
src/ru/hse/client/AccountManager.py:14:1: F811 redefinition of unused 'Lock' from line 3
src/ru/hse/client/AccountManager.py:88:59: E225 missing whitespace around operator
src/ru/hse/client/AccountManager.py:19:80: E501 line too long (93 > 79 characters)

$ pyrefly check
ERROR Could not find name `random` [unknown-name]
ERROR Cannot set item in `list[None]` [unsupported-operation]
ERROR Expected a callable, got `str` [not-callable]
ERROR Instance method `helper_function` must accept the instance as its first positional parameter [bad-function-definition]
ERROR Argument `str | None` is not assignable to parameter `password` with type `str` in function `AccountManager.call_register` [bad-argument-type]
ERROR Expected 1 positional argument, got 2 in function `ru.hse.OperationException.OperationException.__init__` [bad-argument-count]
ERROR Missing argument `resp` in function `ru.hse.OperationException.OperationException.__init__` [missing-argument]
ERROR Unexpected keyword argument `code` in function `ru.hse.OperationException.OperationException.__init__` [unexpected-keyword]
 WARN Cannot find type stubs for module `requests` [untyped-import]
ERROR Class member `ApiClient.deposit` overrides parent class `IAccountDataSource` in an inconsistent manner [bad-override-param-name]
ERROR Cannot index into `Collection[OperationException]` [bad-index]
 INFO 18 errors (1 warning)

$ vulture src
src/ru/hse/client/AccountManager.py:1: unused import 'atexit' (90% confidence)
src/ru/hse/client/AccountManager.py:5: unused import 'Dict' (90% confidence)

$ bandit -r src
>> Issue: [B107:hardcoded_password_default] Possible hardcoded password: ''
   Location: src/ru/hse/client/AccountManager.py:29:4
>> Issue: [B101:assert_used] Use of assert detected. The enclosed code will be removed when compiling to optimised byte code.
   Location: src/ru/hse/client/AccountManager.py:98:8
Files skipped (0):
```

</details>

<details>
<summary>После исправлений</summary>

#### 1. Black

```text
$ black --check --diff src tests vulture_whitelist.py
All done! ✨ 🍰 ✨
18 files would be left unchanged.
```

Код возврата — 0

#### 2. Flake8

```text
$ flake8 src --extend-ignore=CCR001
```

Код возврата — 0

#### 3. Когнитивная сложность

```text
$ flake8 src --max-cognitive-complexity=7 --select=CCR001
```

Код возврата — 0

#### 4. Pyrefly

```text
$ pyrefly check
 INFO Checking project configured at `pyrefly.toml`
 INFO 0 errors
```

Код возврата — 0

#### 5. Vulture · src

```text
$ vulture src vulture_whitelist.py
```

Код возврата — 0

#### Vulture · tests

```text
$ vulture tests vulture_whitelist.py
```

Код возврата — 0

#### 6. Bandit · src

```text
$ bandit -r src
[main]	INFO	profile include tests: None
[main]	INFO	profile exclude tests: None
[main]	INFO	cli include tests: None
[main]	INFO	cli exclude tests: None
[main]	INFO	running on Python 3.12.16
Run started:2026-12-13 20:04:27.809238+00:00

Test results:
	No issues identified.

Code scanned:
	Total lines of code: 466
	Total lines skipped (#nosec): 0
	Total potential issues skipped due to specifically being disabled (e.g., #nosec BXXX): 0

Run metrics:
	Total issues (by severity):
		Undefined: 0
		Low: 0
		Medium: 0
		High: 0
	Total issues (by confidence):
		Undefined: 0
		Low: 0
		Medium: 0
		High: 0
Files skipped (0):
```

Код возврата — 0

#### Bandit · tests

```text
$ bandit -r tests -c bandit-tests.yaml
[main]	INFO	profile include tests: None
[main]	INFO	profile exclude tests: None
[main]	INFO	cli include tests: None
[main]	INFO	cli exclude tests: None
[main]	INFO	using config: bandit-tests.yaml
[main]	INFO	running on Python 3.12.16
Run started:2026-12-13 20:04:27.988401+00:00

Test results:
	No issues identified.

Code scanned:
	Total lines of code: 1220
	Total lines skipped (#nosec): 0
	Total potential issues skipped due to specifically being disabled (e.g., #nosec BXXX): 2

Run metrics:
	Total issues (by severity):
		Undefined: 0
		Low: 0
		Medium: 0
		High: 0
	Total issues (by confidence):
		Undefined: 0
		Low: 0
		Medium: 0
		High: 0
Files skipped (0):
```

Код возврата — 0

#### 7. Pytest

```text
$ python -m pytest -q
.......................................................................  [100%]
71 passed in 5.85s
```

Код возврата — 0

</details>
