# Как выложить расширение в Firefox (addons.mozilla.org)

Магазин дополнений Firefox называется AMO (addons.mozilla.org). Код тот же, что для Chrome,
меняется только манифест: `tools/pack.py` собирает отдельный zip. Картинки берутся из этой же
папки. Тексты ниже на английском, русском и казахском, копировать из этого файла в редакторе.

## 1. Собрать и проверить

```bash
uv run --project packages/qazaq_nlp python apps/extension/tools/pack.py --unpacked
cd dist/shala-qazaq-extension-<версия>-firefox && npx web-ext@10.8.0 lint
```

В магазин идёт `dist/shala-qazaq-extension-<версия>-firefox.zip`. Линтер должен показать 0 ошибок
(одно предупреждение про Android ожидаемо, см. ниже): это та же проверка, которую AMO делает
при загрузке.

Проверить у себя: в Firefox открыть `about:debugging#/runtime/this-firefox`, **Загрузить временное
дополнение…** (Load Temporary Add-on…), выбрать `manifest.json` в папке
`dist/shala-qazaq-extension-<версия>-firefox`. Оно живёт до перезапуска Firefox.

## 2. Аккаунт

1. Открыть https://addons.mozilla.org/developers/ и войти через аккаунт Mozilla (если его нет,
   создать, это бесплатно).
2. Принять соглашение разработчика (Developer Agreement). Mozilla может попросить включить
   двухэтапную проверку в аккаунте: для разработчиков она обязательна.
3. Имя разработчика (Display name) видно всем на странице дополнения. Почта не видна.

## 3. Загрузить

1. **Submit a New Add-on.**
2. Где распространять: **On this site** (в каталоге AMO, его найдут в поиске).
3. Загрузить `...-firefox.zip`. Галочки платформ: **Firefox** да, **Firefox for Android** нет.
   Её не нужно снимать руками: в манифесте нет ключа `gecko_android`, и AMO сам ставит только
   компьютер. Если галочка Android серая и стоит, в zip попал этот ключ, тогда сборка старая.
   На телефоне расширение не проверено.
4. AMO сразу прогонит автоматическую проверку. Ошибок быть не должно. Будет одно предупреждение
   `KEY_FIREFOX_ANDROID_UNSUPPORTED_BY_MIN_VERSION` про Firefox for Android: на Android мы не
   выходим, его можно пропустить.
5. Вопрос про исходники (**Do you need to submit source code?**): **No**. Код обычный
   JavaScript без сборки и сжатия, AMO видит его как есть.

## 4. Описание

**Name:** Shala Qazaq

**Add-on URL:** `shala-qazaq` (получится addons.mozilla.org/firefox/addon/shala-qazaq).

**Summary** (подставится из манифеста, не больше 250 символов):
Autocorrect and suggestions for mixed Kazakh-Russian chat text. Off on every site until you turn it on.

**Description:** основной язык страницы английский (в пакете нет `_locales`). Вставить
английское описание ниже. Потом, на странице редактирования, выбрать в списке языков русский
и вставить русское. Если в списке есть казахский (Қазақша), туда казахское.

**This add-on is experimental:** нет. **Requires payment:** нет.

**Categories:** Language Support и Social & Communication.

**Support email:** можно оставить пустым или указать почту для вопросов. **Support website:**
https://shala.alimberdi.tech

**License:** репозиторий закрытый, лицензии у него нет. Подходит **All Rights Reserved**. Код
расширения всё равно может прочитать любой, кто его скачает, лицензия говорит только, можно ли
его брать себе. Если захотите открыть код, MIT.

**Privacy policy:** поставить галочку **This add-on has a privacy policy** и вставить текст из
раздела «Privacy policy» ниже.

**Notes to Reviewer:** текст из раздела «Notes to reviewer» ниже. Его видит только проверяющий.

**Screenshots** (1280×800, те же, что в Chrome). В форме отправки их нет: AMO просит их уже
после отправки, на странице **Edit Product Page** (Изменить страницу продукта), раздел
**Images** / **Media**. Там же можно поправить описание. По порядку, с подписями:

1. `screenshot-1-letters.png`: Kazakh letters come back on space.
2. `screenshot-2-suggestions.png`: Suggestions under the cursor.
3. `screenshot-3-slang.png`: Slang stays, the full form is only suggested.
4. `screenshot-4-privacy.png`: Off by default, one switch per site.

Иконка берётся из манифеста.

### Description (English, main)

```
Shala Qazaq helps you write mixed Kazakh-Russian chat text the way people actually type it.

What it does:
• Puts Kazakh letters back: калай → қалай, жаксы → жақсы, корем → көрем. Just press space.
• Fixes clear typos: отрмын → отырмын. When unsure it only suggests: рахмт → рахмет.
• Suggests how to finish the word and which word comes next. Tab takes the first suggestion, Alt+1, 2, 3 the one you want, Esc hides them.
• Keeps your style: slang like "крч" stays, the full form "короче" only shows up as a suggestion.
• Backspace right after a replacement puts your word back. The changed word glows for a moment.
• Menu and a short guide in Kazakh, Russian and English.

Privacy:
• Off on every site by default. You turn it on per site and Firefox asks you to allow that site. It has no access to any other site.
• Never reads password, card, one-time code, email or phone fields.
• Only the current line up to the cursor, at most 300 characters, goes to the server. The server answers at once and stores nothing.
• No ads, no trackers, no accounts.

How it works: classic language processing (n-grams, TF-IDF, weighted Levenshtein distance), no neural networks.

Try it without installing: https://shala.alimberdi.tech
Privacy: https://shala.alimberdi.tech/privacy
```

### Description (Russian)

```
Shala Qazaq помогает писать в чатах на смешанном казахско-русском, как люди пишут на самом деле.

Что делает:
• Возвращает казахские буквы: калай → қалай, жаксы → жақсы, корем → көрем. Просто нажмите пробел.
• Исправляет явные опечатки: отрмын → отырмын. Если не уверено, только предлагает: рахмт → рахмет.
• Подсказывает, как закончить слово и какое слово написать дальше. Tab берёт первую подсказку, Alt+1, 2, 3 нужную, Esc скрывает.
• Не трогает ваш стиль: сленг вроде «крч» остаётся, полная форма «короче» появляется только в подсказках.
• Backspace сразу после замены возвращает слово как было. Заменённое слово на секунду подсвечивается.
• Меню и короткий гид на казахском, русском и английском.

Приватность:
• По умолчанию выключено на всех сайтах. Включается переключателем только для нужного сайта, Firefox спросит доступ к нему. К остальным сайтам у расширения доступа нет.
• Никогда не читает поля паролей, банковских карт, одноразовых кодов, почты и телефона.
• На сервер уходит только текущая строка до курсора, не больше 300 символов. Сервер сразу отвечает и ничего не сохраняет.
• Без рекламы, трекеров и аккаунтов.

Как это работает: классические методы обработки языка (n-граммы, TF-IDF, взвешенное расстояние Левенштейна), без нейросетей.

Попробовать без установки: https://shala.alimberdi.tech
Конфиденциальность: https://shala.alimberdi.tech/privacy
```

### Description (Kazakh)

```
Shala Qazaq аралас қазақша-орысша чатта адамдар шынымен қалай жазса, солай жазуға көмектеседі.

Не істейді:
• Қазақ әріптерін қайтарады: калай → қалай, жаксы → жақсы, корем → көрем. Тек бос орынды басыңыз.
• Анық қателерді түзетеді: отрмын → отырмын. Сенімсіз болса, тек ұсынады: рахмт → рахмет.
• Сөзді қалай аяқтау керегін және келесі сөзді ұсынады. Tab бірінші ұсынысты алады, Alt+1, 2, 3 керегін, Esc жасырады.
• Стиліңізге тимейді: «крч» сияқты сленг қалады, толық «короче» тек ұсыныстарда шығады.
• Ауыстырудан кейін бірден Backspace сөзді қайтарады. Ауыстырылған сөз бір сәтке белгіленеді.
• Мәзір мен қысқа нұсқаулық қазақ, орыс және ағылшын тілдерінде.

Құпиялылық:
• Әдепкі бойынша барлық сайтта өшірулі. Тек өзіңізге керек сайтта қосасыз, Firefox оған рұқсат сұрайды. Басқа сайттарға кеңейтпенің қолы жетпейді.
• Құпиясөз, банк картасы, бір реттік код, пошта және телефон өрістерін ешқашан оқымайды.
• Серверге курсорға дейінгі ағымдағы жол ғана барады, 300 таңбадан аспайды. Сервер бірден жауап береді және ештеңе сақтамайды.
• Жарнамасыз, трекерсіз, аккаунтсыз.

Қалай жұмыс істейді: тілді өңдеудің классикалық әдістері (n-граммалар, TF-IDF, салмақталған Левенштейн қашықтығы), нейрожелісіз.

Орнатпай көріңіз: https://shala.alimberdi.tech
Құпиялылық: https://shala.alimberdi.tech/privacy
```

### Privacy policy

```
Shala Qazaq is off on every site until you turn it on for that site.

On a site where it is on, it sends the current line of text up to the cursor (at most the last 300 characters) and the suggestion settings to https://shala.alimberdi.tech, the extension's own server. The server works out fixes and suggestions, answers at once and stores none of the text. Only when the server cannot answer does the web server write an error line with the IP address, to find the cause; it holds no text and is deleted after 14 days. Cloudflare carries the requests to the server, which runs on Amazon Web Services (Stockholm).

The extension never reads password, bank card, one-time code, email, phone, URL or search fields.

Your settings (which sites are on, the pause switch, the server address, the language) stay in the browser's local storage on your computer.

No analytics, no ads, no accounts. Nothing is sold or shared with anyone.

Full policy in Kazakh, Russian and English: https://shala.alimberdi.tech/privacy
```

### Notes to reviewer

```
The extension is off on every site by default; nothing runs until the user turns a site on.

To test:
1. Open any page with a plain text box, for example https://pastebin.com.
2. Click the Shala Qazaq toolbar icon and switch on "On this site". Firefox asks for access to that one site: allow it.
3. Type "калай " (with a space): it becomes "қалай".
4. Type "кал": a strip of suggestions appears under the cursor; Tab takes the first one, Esc hides it.

Network: the background script sends the text before the cursor (at most 300 characters) to https://shala.alimberdi.tech/api/correct and /api/suggest, and /api/health from the popup. That is the project's own server (its public demo page is https://shala.alimberdi.tech). No other requests.

Permissions: storage for settings; activeTab so the popup knows the current site and can check that Firefox lets extensions run there; scripting to run the page script only on the sites the user turned on. Optional host permissions are asked for one site at a time and given back when the site is turned off.

Code: plain JavaScript, no build step, no minified or third-party code. The bundled font is Inter (SIL Open Font License, fonts/LICENSE).
```

## 5. Отправить

**Submit Version.** Сначала автоматическая проверка, обычно несколько минут. Если она прошла,
дополнение часто появляется в каталоге в тот же день. Человек из Mozilla может посмотреть код
позже, уже после публикации. Если найдёт проблему, напишет на почту аккаунта.

При установке Firefox покажет, что расширение отправляет «личную переписку» и «содержимое
сайтов». Это из манифеста (`data_collection_permissions`) и совпадает с ответами в форме Chrome.

## 6. Обновления

Поднять `version` в `manifest.json`, собрать `pack.py`, на странице дополнения **Upload New
Version** и загрузить новый `...-firefox.zip`. ID дополнения (`shala-qazaq@alimberdi.tech`)
менять нельзя никогда: по нему Firefox узнаёт, что это обновление того же дополнения.
