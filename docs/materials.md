# Все материалы проекта в одном месте

Список для команды: что открыть, чтобы понять проект и подготовиться к защите. Ссылки на GitHub
работают для тех, кого добавили в репозиторий.

## Посмотреть вживую

| Что | Где |
|---|---|
| Сайт, где можно попробовать клавиатуру | https://shala.alimberdi.tech |
| Конфиденциальность (казахский, русский, английский) | https://shala.alimberdi.tech/privacy |
| Расширение для Chrome | https://chromewebstore.google.com/detail/ojoojhockgcgjobnijekacknahaimjhb |
| Расширение для Firefox | ссылка появится после проверки Mozilla (пока zip, как поставить: ниже) |
| Опрос, через который собирали данные | https://survey.alimberdi.tech |

**Поставить расширение из zip.** Chrome: распаковать `shala-qazaq-extension-0.5.0.zip` в папку,
открыть `chrome://extensions`, включить «Режим разработчика», нажать «Загрузить распакованное» и
выбрать папку. Firefox: открыть `about:debugging#/runtime/this-firefox`, «Загрузить временное
дополнение…» и выбрать `shala-qazaq-extension-0.5.0-firefox.zip` (до перезапуска Firefox). Потом на
нужном сайте открыть значок расширения и включить «На этом сайте».

## Защита

| Что | Где | Зачем |
|---|---|---|
| Слайды (7 штук, с заметками докладчика) | Claude-артефакт «Shala Qazaq: защита», ссылку присылает Адильхан | показывать на защите |
| Обзор проекта одной страницей | https://claude.ai/artifact/P8rSwbVSLopMzA3RaGpZTH | прочитать первым, за 10 минут |
| Гид по защите | [docs/defense/guide.md](defense/guide.md) | весь проект простыми словами, вопросы и ответы |
| Шпаргалка с цифрами | [docs/defense/cheatsheet.md](defense/cheatsheet.md) | все числа на одном экране |
| Ноутбук с результатами | [research/defense/shala_qazaq.ipynb](../research/defense/shala_qazaq.ipynb) | открывается на GitHub, таблицы уже посчитаны |
| Черновик статьи (английский) | [docs/paper/paper.md](paper/paper.md) | метод, данные, результаты, ограничения |

## Как мы к этому пришли

Заметки по этапам, по-русски: что сделали, зачем и какие цифры получили.

0. [Обзор](stages/00-overview.md)
1. [Метрики](stages/01-metrics.md)
2. [Языковая модель](stages/02-language-model.md)
3. [Подсказка следующего слова](stages/03-prediction.md)
4. [Синтетический тест](stages/04-synthetic-test.md)
5. [Больше данных и незнакомые слова](stages/05-bigger-data-and-unknown-words.md)
6. [Опечатки и имена](stages/06-typos-and-names.md)
7. [Расширение для Chrome](stages/07-chrome-extension.md)
8. [Общая модель для сервера](stages/08-shared-model.md)

## Данные

- [Как собирали данные](data-collection.md) и [что в них](data.md).
- [Как размечали тест](labelling-test-set.md).
- Сами данные (чаты, ответы опроса, разметка) лежат только на компьютере Адильхана и на общем
  Google Drive команды. В git их нет и не будет.

## Для тех, кто читает код

- [README](../README.md): что где лежит и как запустить.
- [Архитектура](architecture.md), [безопасность](security.md), [решения и почему](decisions.md).
- Учебная копия проекта с подробными комментариями на русском в каждом файле лежит у Адильхана
  локально (`shala-qazaq-study`, начинать с `00-НАЧНИ-ОТСЮДА.md`). Можно попросить архивом.
