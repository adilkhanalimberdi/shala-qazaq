// The about page in three languages, for page.js.
// Numbers from research/final (the real test, run once) and research/autocorrect (dev).

const TEXTS = {
  kk: {
    pageTitle: "Shala Qazaq: жоба туралы",
    languages: "Тіл",
    title: "Жоба туралы",
    lead: "Shala Qazaq аралас қазақша-орысша мәтінді чатта жазатындай жазуға көмектеседі: қазақ " +
      "әріптерін қайтарады, қателерді түзетеді және сөз ұсынады. Бұл SDU студенттерінің NLP " +
      "курсына (INF 376) арналған жобасы.",
    whatTitle: "Не істейді",
    whatLetters: "Қазақ әріптерін қайтарады: калай → қалай, жаксы → жақсы.",
    whatTypos: "Анық қателерді түзетеді: отрмын → отырмын. Сенімсіз болса, тек ұсынады.",
    whatComplete: "Сөзді аяқтайды және келесі сөзді ұсынады: кал → қалай.",
    whatSlang: "Сленгке тимейді: «крч» қалады, «короче» тек ұсыныстарда шығады.",
    howTitle: "Қалай жұмыс істейді",
    howNote: "Тек тілді өңдеудің классикалық әдістері, нейрожелісіз. Әр аяқталған сөз бес " +
      "қадамнан өтеді және ауыстыру терілген сөзден анық ықтималдырақ болғанда ғана өзгереді:",
    howGuard: "Латын әрпіне, капсқа, есімдерге және сленгке тимейді.",
    howLetters: "Сөзден қазақ әріптерін алып тастайды (қалай → калай) және осы қаңқа бойынша " +
      "нұсқаларды табады. N-грамма моделі мен көрші сөздердің тілі ең жақсысын таңдайды.",
    howForms: "Таныс емес формаларды түбір мен жалғаудан үндестік заңы бойынша құрастырады.",
    howTypos: "Қателер үшін әріп n-граммалары (TF-IDF) арқылы ұқсас сөздерді іздейді және " +
      "салмақталған Левенштейн қашықтығымен салыстырады: «қ» орнына «к» жазу кездейсоқ қатеден " +
      "әлдеқайда арзан.",
    howUnsure: "Сенімсіз болса, сөзді қалдырып, ұсыныстарды көрсетеді.",
    accuracyTitle: "Қаншалықты дәл",
    accuracyTest: "Бағдарлама көрмеген чаттың 1 379 сөзінде бір рет тексерілді: автоауыстырудан " +
      "кейін сөздердің 92.0% дұрыс (онсыз 91.8%: чаттағы сөздердің көбі онсыз да дұрыс). Қате " +
      "сөздің дұрыс формасы 38.9% жағдайда бірінші, 42.5% жағдайда алғашқы үштікте. Дұрыс " +
      "сөздердің 2.0% бұзылады.",
    accuracyLetters: "Белгіленген 346 сөзде қазақ әріптері 99.3% жағдайда қайтарылады.",
    accuracyLesson: "Басты сабақ: чатта көп түзетуден гөрі дұрыс сөздерді бұзбау маңыздырақ.",
    accuracyOnline: "Бұл сайттағы модель тек чаттардың ортақ тілін және ашық мәтіндерді біледі, " +
      "хабарламалар мен есімдерсіз. Дәлдігі толық модельмен шамалас.",
    extensionTitle: "Chrome кеңейтпесі",
    extensionNote: "Дәл осылай Chrome-дағы кез келген енгізу өрісінде жұмыс істейді. Әдепкі " +
      "бойынша барлық сайтта өшірулі, жеке сайт үшін қосылады.",
    teamTitle: "Команда",
    teamNote: "SDU-дің үш студенті, NLP курсы (INF 376), 2026. Деректерді өз чаттарымыздан және " +
      "survey.alimberdi.tech сауалнамасы арқылы жинадық. Хат-хабар команда компьютерлерінен " +
      "шықпайды.",
    tryLink: "Байқап көру",
    privacyLink: "Құпиялылық",
  },
  ru: {
    pageTitle: "Shala Qazaq: о проекте",
    languages: "Язык",
    title: "О проекте",
    lead: "Shala Qazaq помогает писать на смешанном казахско-русском так, как пишут в чатах: " +
      "возвращает казахские буквы, исправляет опечатки и подсказывает слова. Это студенческий " +
      "проект SDU для курса NLP (INF 376).",
    whatTitle: "Что умеет",
    whatLetters: "Возвращает казахские буквы: калай → қалай, жаксы → жақсы.",
    whatTypos: "Исправляет явные опечатки: отрмын → отырмын. Если не уверена, только предлагает.",
    whatComplete: "Дописывает слово и подсказывает следующее: кал → қалай.",
    whatSlang: "Не трогает сленг: «крч» остаётся, «короче» появляется только в подсказках.",
    howTitle: "Как работает",
    howNote: "Только классические методы обработки языка, без нейросетей. Каждое законченное " +
      "слово проходит пять шагов и меняется, только если замена явно вероятнее того, что " +
      "напечатано:",
    howGuard: "Латиницу, капс, имена и сленг не трогает.",
    howLetters: "Убирает из слова казахские буквы (қалай → калай) и по этому скелету находит " +
      "варианты. N-граммная модель и язык соседних слов выбирают лучший.",
    howForms: "Незнакомые формы собирает из основы и окончания по закону сингармонизма.",
    howTypos: "Для опечаток ищет похожие слова по буквенным n-граммам (TF-IDF) и сравнивает " +
      "взвешенным расстоянием Левенштейна: «к» вместо «қ» стоит намного дешевле случайной " +
      "опечатки.",
    howUnsure: "Если не уверена, оставляет слово и показывает подсказки.",
    accuracyTitle: "Насколько точно",
    accuracyTest: "Проверка один раз на 1 379 словах из чата, который программа не видела: после " +
      "автозамены верны 92.0% слов (без неё 91.8%: почти все слова в чате и так правильные). " +
      "Правильная форма ошибочного слова первая в 38.9% случаев, в первой тройке в 42.5%. " +
      "Правильные слова портятся в 2.0% случаев.",
    accuracyLetters: "Казахские буквы на 346 размеченных словах возвращаются в 99.3% случаев.",
    accuracyLesson: "Главный урок: в чате важнее не портить правильные слова, чем исправить " +
      "побольше.",
    accuracyOnline: "Модель на этом сайте знает только общий язык чатов и открытые тексты, без " +
      "самих сообщений и имён. Точность у неё почти та же, что у полной модели.",
    extensionTitle: "Расширение для Chrome",
    extensionNote: "То же самое работает в любом поле ввода в Chrome. По умолчанию расширение " +
      "выключено везде и включается для отдельного сайта.",
    teamTitle: "Команда",
    teamNote: "Три студента SDU, курс NLP (INF 376), 2026. Данные собирали из своих чатов и " +
      "через опрос survey.alimberdi.tech. Переписка не покидает компьютеры команды.",
    tryLink: "Попробовать",
    privacyLink: "Конфиденциальность",
  },
  en: {
    pageTitle: "Shala Qazaq: about",
    languages: "Language",
    title: "About",
    lead: "Shala Qazaq helps you write mixed Kazakh-Russian text the way people type it in " +
      "chats: it puts Kazakh letters back, fixes typos and suggests words. It is a student " +
      "project at SDU for the NLP course INF 376.",
    whatTitle: "What it does",
    whatLetters: "Puts Kazakh letters back: калай → қалай, жаксы → жақсы.",
    whatTypos: "Fixes clear typos: отрмын → отырмын. When unsure, it only suggests.",
    whatComplete: "Finishes the word and suggests the next one: кал → қалай.",
    whatSlang: "Leaves slang alone: \"крч\" stays, \"короче\" only shows up as a suggestion.",
    howTitle: "How it works",
    howNote: "Classic language processing only, no neural networks. Every finished word goes " +
      "through five steps and changes only when the change is clearly more likely than what " +
      "was typed:",
    howGuard: "Latin script, caps, names and slang are left alone.",
    howLetters: "It strips the Kazakh letters from the word (қалай → калай) and finds the " +
      "candidates by that skeleton. An n-gram model and the language of the nearby words pick " +
      "the best one.",
    howForms: "Unknown forms are built from a stem and an ending by the rules of vowel harmony.",
    howTypos: "For typos it finds similar words by character n-grams (TF-IDF) and compares them " +
      "with a weighted Levenshtein distance: \"к\" for \"қ\" costs far less than a random typo.",
    howUnsure: "When unsure, it keeps the word and shows suggestions.",
    accuracyTitle: "How accurate",
    accuracyTest: "Tested once on 1,379 words from a chat the program never saw: after " +
      "autocorrect 92.0% of words are right (91.8% without it: most words in a chat are " +
      "already right). The right form of a misspelled word comes first in 38.9% of cases and " +
      "in the top three in 42.5%. Correct words get broken in 2.0% of cases.",
    accuracyLetters: "Kazakh letters come back in 99.3% of cases on 346 labelled words.",
    accuracyLesson: "The main lesson: in chat, not breaking correct words matters more than " +
      "fixing many.",
    accuracyOnline: "The model on this site knows only the common language of the chats and " +
      "public texts, without the messages themselves or names. It is almost as accurate as the " +
      "full model.",
    extensionTitle: "Chrome extension",
    extensionNote: "The same works in any text field in Chrome. The extension is off on every " +
      "site by default and you turn it on per site.",
    teamTitle: "Team",
    teamNote: "Three SDU students, NLP course INF 376, 2026. The data came from our own chats " +
      "and the survey at survey.alimberdi.tech. The messages never leave the team's computers.",
    tryLink: "Try it",
    privacyLink: "Privacy",
  },
};
