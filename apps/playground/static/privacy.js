// The privacy page in three languages, for page.js.

const TEXTS = {
  kk: {
    pageTitle: "Shala Qazaq: құпиялылық",
    languages: "Тіл",
    title: "Құпиялылық",
    lead: "Shala Qazaq аралас қазақша-орысша мәтіндегі сөздерді түзетеді және ұсынады. Бұл " +
      "shala.alimberdi.tech сайты және Chrome мен Firefox-қа арналған кеңейтпе. Терілген мәтін тек жауап беру үшін " +
      "керек және ешқайда сақталмайды.",
    sentTitle: "Серверге не жіберіледі",
    sentLine: "Курсорға дейінгі ағымдағы жол, соңғы 300 таңбадан аспайды.",
    sentSettings: "Ұсыныс баптаулары: қай түзетулер қосулы екені.",
    sentNote: "Сервер түзетулер мен ұсыныстарды есептеп, бірден жауап береді. Кеңейтпе тек өзіңіз " +
      "қосқан сайттарда жұмыс істейді: басқа сайттарға браузер оған рұқсат бермейді. Ол құпиясөз, банк картасы, бір реттік код, пошта, телефон, " +
      "сілтеме және іздеу өрістерін ешқашан оқымайды.",
    tryLink: "Байқап көру",
    aboutLink: "Жоба туралы",
    keptTitle: "Не сақталады",
    keptServer: "Серверде: терілген мәтіннің ешбір бөлігі сақталмайды.",
    keptBrowser: "Браузеріңізде: сайттағы баптаулар мен тақырып, кеңейтпедегі қосулы сайттар " +
      "тізімі мен сервер мекенжайы. Олар компьютеріңізден шықпайды. Беттегі тарих тек ашық " +
      "қойындыда ғана тұрады.",
    failureTitle: "Сервер бұзылса",
    failureNote: "Сервер жауап бере алмаған кезде, себебін табу үшін веб-сервер IP-мекенжайы бар " +
      "қате туралы жол жазады. Онда мәтін жоқ. Мұндай жазбалар 14 күннен кейін өшіріледі.",
    othersTitle: "Тағы кім қатысады",
    othersCloudflare: "Cloudflare сұраныстарды біздің серверге жеткізеді және оны шабуылдардан " +
      "қорғайды.",
    othersAws: "Сервер Amazon Web Services-те тұр (Стокгольм).",
    noneTitle: "Не жоқ",
    noneAds: "Жарнама, трекерлер, аккаунттар.",
    noneSale: "Деректерді сату немесе біреуге беру.",
    noneTraining: "Мәтініңізбен модельді оқыту: модель алдын ала жасалған, сұраныстарыңыз оны " +
      "өзгертпейді.",
    modelTitle: "Модель",
    modelNote: "Модель әртүрлі чаттарда көп адам қолданған жиі сөздер мен тіркестерді және ашық " +
      "мәтіндерді ғана біледі. Чаттардағы есімдер онда жоқ.",
  },
  ru: {
    pageTitle: "Shala Qazaq: конфиденциальность",
    languages: "Язык",
    title: "Конфиденциальность",
    lead: "Shala Qazaq исправляет и подсказывает слова в смешанном казахско-русском тексте. Это " +
      "сайт shala.alimberdi.tech и расширение для Chrome и Firefox. Набранный текст нужен только " +
      "для ответа и нигде не сохраняется.",
    sentTitle: "Что уходит на сервер",
    sentLine: "Текущая строка до курсора, не больше 300 последних символов.",
    sentSettings: "Настройки подсказок: какие исправления включены.",
    sentNote: "Сервер считает исправления и подсказки и сразу отвечает. Расширение работает только " +
      "на сайтах, где вы сами его включили: к остальным браузер не даёт ему доступа. Оно никогда не читает поля паролей, банковских карт, " +
      "одноразовых кодов, почты, телефона, ссылок и поиска.",
    tryLink: "Попробовать",
    aboutLink: "О проекте",
    keptTitle: "Что сохраняется",
    keptServer: "На сервере: ничего из набранного текста.",
    keptBrowser: "В вашем браузере: настройки и тема на сайте, список включённых сайтов и адрес " +
      "сервера в расширении. Они не покидают ваш компьютер. История на странице живёт только в " +
      "открытой вкладке.",
    failureTitle: "Если сервер сломался",
    failureNote: "Когда сервер не может ответить, веб-сервер записывает строку об ошибке с " +
      "IP-адресом, чтобы мы могли найти причину. Текста там нет. Такие записи удаляются через " +
      "14 дней.",
    othersTitle: "Кто ещё участвует",
    othersCloudflare: "Cloudflare передаёт запросы до нашего сервера и защищает его от атак.",
    othersAws: "Сервер стоит в Amazon Web Services (Стокгольм).",
    noneTitle: "Чего нет",
    noneAds: "Рекламы, трекеров, аккаунтов.",
    noneSale: "Продажи и передачи данных кому-либо.",
    noneTraining: "Обучения модели на вашем тексте: модель собрана заранее и от ваших запросов " +
      "не меняется.",
    modelTitle: "Модель",
    modelNote: "Модель знает только частые слова и словосочетания, которые встречались у многих " +
      "людей в разных чатах, и общедоступные тексты. Имён из чатов в ней нет.",
  },
  en: {
    pageTitle: "Shala Qazaq: privacy",
    languages: "Language",
    title: "Privacy",
    lead: "Shala Qazaq fixes and suggests words in mixed Kazakh-Russian text. It is the site " +
      "shala.alimberdi.tech and an extension for Chrome and Firefox. What you type is used only " +
      "to answer and is never stored.",
    sentTitle: "What is sent to the server",
    sentLine: "The current line up to the cursor, at most the last 300 characters.",
    sentSettings: "The suggestion settings: which fixes are on.",
    sentNote: "The server works out the fixes and suggestions and answers at once. The extension " +
      "works only on sites where you turned it on: the browser gives it no access to any other site. It never reads password, card, one-time code, " +
      "email, phone, URL or search fields.",
    tryLink: "Try it",
    aboutLink: "About",
    keptTitle: "What is kept",
    keptServer: "On the server: none of the typed text.",
    keptBrowser: "In your browser: the settings and theme on the site, and the list of sites and " +
      "the server address in the extension. They never leave your computer. The history on the " +
      "page lives only in the open tab.",
    failureTitle: "If the server breaks",
    failureNote: "When the server cannot answer, the web server writes an error line with the IP " +
      "address, so we can find the cause. It holds no text. Such lines are deleted after 14 days.",
    othersTitle: "Who else is involved",
    othersCloudflare: "Cloudflare carries requests to our server and protects it from attacks.",
    othersAws: "The server runs on Amazon Web Services (Stockholm).",
    noneTitle: "What there is not",
    noneAds: "Ads, trackers or accounts.",
    noneSale: "Selling or sharing data with anyone.",
    noneTraining: "Training on your text: the model was built in advance and your requests do " +
      "not change it.",
    modelTitle: "The model",
    modelNote: "The model knows only frequent words and phrases that many people used in " +
      "different chats, and public texts. It holds no names from the chats.",
  },
};
