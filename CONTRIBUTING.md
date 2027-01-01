# Contributing

Run `python -m unittest -v` before submitting changes. Use fake clients with
httpx.MockTransport. Include both languages in i18n.py and match placeholders.
Report the Python and wg-easy versions, action, expected result and actual result.
Never attach real tokens, database files, QR codes, VPN profiles or private keys.

# Участие в разработке

Перед отправкой изменений запустите `python -m unittest -v`. Используйте
тестовые данные и httpx.MockTransport. Изменяйте оба перевода в i18n.py.
В отчёте об ошибке укажите версии Python и wg-easy, шаги и результат.
Не публикуйте токены, базы, QR-коды, конфигурации и закрытые ключи.
