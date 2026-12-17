# Chrome Web Store: what to paste

Everything the developer dashboard asks for, ready to copy. The images are in this folder. The
zip comes from `tools/pack.py`. How to publish, step by step: `README.md` next to this file.

## Store listing tab

**Name** (from the manifest): Shala Qazaq

**Summary** (from the manifest, 132 characters at most):
Autocorrect and suggestions for mixed Kazakh-Russian chat text. Off on every site until you turn it on.

**Category:** Communication ("Общение и связь").

**Language:** Russian. The store has no Kazakh at all (its 55 languages do not include `kk`), and
the package has no `_locales`, so the dashboard shows one description "for all languages". Paste
the three descriptions below into it one after another: Russian, Kazakh, English, with an empty
line between them. Copy from this file in an editor, not from the GitHub page, or the line breaks
are lost.

**Official URL:** optional, leave it empty. It lists only sites verified in Google Search Console
under the same Google account; to fill it later, verify the domain there (a TXT record in
Cloudflare DNS) and pick it from the list.

**Homepage URL:** https://shala.alimberdi.tech

**Support URL:** leave empty. The repository is private, so its issues page would not open for
people; the store shows the developer contact email anyway.

**Mature content:** off.

**Icon:** `icons/icon-128.png` from the zip (the dashboard reads it from the manifest).

**Screenshots** (1280×800), in this order:

1. `screenshot-1-letters.png`: Kazakh letters come back on space, the changed word glows.
2. `screenshot-2-suggestions.png`: the suggestion strip under the cursor and its keys.
3. `screenshot-3-slang.png`: slang stays, the full form is only suggested.
4. `screenshot-4-privacy.png`: off by default, one switch per site, what is never read.

**Small promo tile** (440×280): `promo-small-440x280.png`.

**Marquee promo tile** (1400×560, optional, used if the store ever features it):
`promo-marquee-1400x560.png`.

### Description (Russian, main)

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
• По умолчанию выключено на всех сайтах. Включается переключателем только для нужного сайта, Chrome спросит доступ к нему. К остальным сайтам у расширения доступа нет.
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
• Әдепкі бойынша барлық сайтта өшірулі. Тек өзіңізге керек сайтта қосасыз, Chrome оған рұқсат сұрайды. Басқа сайттарға кеңейтпенің қолы жетпейді.
• Құпиясөз, банк картасы, бір реттік код, пошта және телефон өрістерін ешқашан оқымайды.
• Серверге курсорға дейінгі ағымдағы жол ғана барады, 300 таңбадан аспайды. Сервер бірден жауап береді және ештеңе сақтамайды.
• Жарнамасыз, трекерсіз, аккаунтсыз.

Қалай жұмыс істейді: тілді өңдеудің классикалық әдістері (n-граммалар, TF-IDF, салмақталған Левенштейн қашықтығы), нейрожелісіз.

Орнатпай көріңіз: https://shala.alimberdi.tech
Құпиялылық: https://shala.alimberdi.tech/privacy
```

### Description (English)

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
• Off on every site by default. You turn it on per site and Chrome asks you to allow that site. It has no access to any other site.
• Never reads password, card, one-time code, email or phone fields.
• Only the current line up to the cursor, at most 300 characters, goes to the server. The server answers at once and stores nothing.
• No ads, no trackers, no accounts.

How it works: classic language processing (n-grams, TF-IDF, weighted Levenshtein distance), no neural networks.

Try it without installing: https://shala.alimberdi.tech
Privacy: https://shala.alimberdi.tech/privacy
```

## Privacy practices tab

**Single purpose:**
Fix and suggest words while the user types mixed Kazakh-Russian text, on the sites where the user turned the extension on.

**Permission justifications:**

| Permission | Why |
|---|---|
| `storage` | Keeps the user's settings on this computer: which sites are turned on, the pause switch, the server address. |
| `activeTab` | Lets the popup read the current site's address, so the user can turn the extension on or off for that site, and check that Chrome lets extensions work on that page (it does not on the Chrome Web Store, for example). The check runs an empty script that reads nothing. |
| `scripting` | Runs the extension's own script only on the sites the user turned on and allowed, including tabs that are already open. |
| Host permission `https://shala.alimberdi.tech/*` | The extension's own server. It receives the line being typed and answers with fixes and suggestions. |
| Optional host permissions `https://*/*`, `http://*/*` | Never granted up front. When the user turns the extension on for a site, Chrome asks for that one site only; turning it off gives the access back. Also asked for one address if the user types a different server in the popup, for example a server on their own computer. |

In the dashboard the host field takes one text: paste the rows from "Host permission" down, one per
line.

**Remote code:** No, I am not using remote code. (The extension only sends and receives JSON; all its code is in the package.)

**Data usage:** tick these two, nothing else:

- **Personal communications**: the chat text the user is typing.
- **Website content**: the same text, read from the field on the page.

Then tick all three statements:

- I do not sell or transfer user data to third parties, outside of the approved use cases.
- I do not use or transfer user data for purposes that are unrelated to my item's single purpose.
- I do not use or transfer user data to determine creditworthiness or for lending purposes.

**Privacy policy URL:** https://shala.alimberdi.tech/privacy

## Distribution tab

- **Payments:** free.
- **Visibility:** Public, or Unlisted to share it by link only.
- **Regions:** all regions.
