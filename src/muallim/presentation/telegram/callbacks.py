from aiogram.filters.callback_data import CallbackData


class GoItem(CallbackData, prefix="go"):
    item_id: str


class Home(CallbackData, prefix="home"):
    """Главный экран."""


class Menu(CallbackData, prefix="menu"):
    """Устаревшая кнопка «Уроки» из сообщений до v0.5 — ведёт на главный экран."""


class Lessons(CallbackData, prefix="lessons"):
    part: int = -1  # -1 — список частей книги
    page: int = 0


class PageOpen(CallbackData, prefix="pg"):
    """Начало урока-страницы ``n``: скан страницы, что на ней, «▶️ Начать»."""

    n: int


class BookPage(CallbackData, prefix="bp"):
    """«📄 Страница книги» из «📖 Подробнее»: картинка страницы, назад — к карточке."""

    page: int
    item_id: str


class Deep(CallbackData, prefix="deep"):
    """«📖 Углублённо» (ADR-0082): подсказка, «Как читается», книга, видеоурок, шпаргалка."""

    item_id: str


class More(CallbackData, prefix="more"):
    """«⋯ Ещё» (ADR-0082): прогресс, знаки, «Наизусть», настройки, «Как заниматься»."""


class Signs(CallbackData, prefix="signs"):
    """Знаки огласовки."""


class LettersSheet(CallbackData, prefix="sheet"):
    """Шпаргалка букв по книге до урока (FR-52, ADR-0062 п. 7). ``item_id`` — карточка, с которой
    открыли («◀️ Назад» на неё); пусто — открыли с «🔤 Знаки»."""

    lesson_id: str
    item_id: str = ""


class Quiz(CallbackData, prefix="quiz"):
    """Открытый или следующий вопрос закрепления (новый раунд — после итога)."""


class QuizAnswer(CallbackData, prefix="qa"):
    """Ответ на вопрос закрепления (ADR-0066): вопрос и варианты — в строке ``quiz_answers``."""

    a: str  # id строки quiz_answers (UUID.hex)
    p: int  # выбранный вариант


class QuizSkip(CallbackData, prefix="qs"):
    """«Не могу сейчас говорить / слушать» на ступенях ②③ (ADR-0066, как в Duolingo)."""

    a: str  # id строки quiz_answers (UUID.hex)


class Help(CallbackData, prefix="help"):
    pass


class Privacy(CallbackData, prefix="privacy"):
    pass


class RecordReference(CallbackData, prefix="record"):
    """Режим учителя: следующее голосовое станет эталоном этой карточки."""

    item_id: str


class ShowProgress(CallbackData, prefix="progress"):
    pass


class Consent(CallbackData, prefix="consent"):
    granted: bool
    then: str = "home"  # куда вернуться: home — после /start, privacy — со страницы данных


class Profile(CallbackData, prefix="pf"):
    """Кнопка прежней анкеты (FR-65): новые не создаются и обработчика нет — старая в чате
    получает «карточка устарела». Удалить вместе с остатками анкеты (TD-FN-178)."""

    q: str
    v: str = ""


class DeleteData(CallbackData, prefix="delete"):
    confirmed: bool


class Noop(CallbackData, prefix="noop"):
    pass


class Again(CallbackData, prefix="again"):
    pass


class Listen(CallbackData, prefix="listen"):
    item_id: str


class Dispute(CallbackData, prefix="dispute"):
    attempt: str  # UUID.hex — 32 символа, укладывается в лимит 64 байта


class DisputeReason(CallbackData, prefix="dreason"):
    attempt: str
    reason: str


class AnnotateAct(CallbackData, prefix="ann"):
    """Разметчик (FR-17, FR-62): clean — чисто, fix — фонемы вручную, bad — плохая запись,
    off — читал не то, self — сам исправился, comment — комментарий, skip — пропустить,
    cancel — отменить ввод фонем, ref — эталон, redo — переделать."""

    a: str  # UUID.hex попытки — 32 символа
    act: str


class AnnotateMark(CallbackData, prefix="am"):
    """Разметка клетками (FR-62, ADR-0079). ``s`` — шаг: c — выбрать слог, k — вид вкл/выкл,
    l — какая буква, o — все буквы, h — что прозвучало (фонема или «-»), n — «не знаю»,
    d — готово. Самая длинная —
    ≈ 48 байт (≤ 64)."""

    a: str  # UUID.hex попытки — 32 символа
    s: str
    c: int = 0  # номер клетки
    k: str = ""  # код вида (MarkKind.code)
    h: str = ""  # что прозвучало: фонема или «-» (никакой)


class Opening(CallbackData, prefix="open"):
    """Кнопки «начала занятия» из старых сообщений (ADR-0050): ведут на главную — само начало
    занятия убрано (ADR-0089). ``start``/``skip`` — что было на кнопке."""

    act: str


class ShareLesson(CallbackData, prefix="share"):
    """«📤 Поделиться» — прислать открытку пройденного урока для пересылки (ADR-0050)."""

    lesson: str


class ShowSettings(CallbackData, prefix="settings"):
    """⚙️ Настройки ученика (FR-51, ADR-0061): ``page`` пусто — экран настроек, ``reminder`` —
    выбор часа напоминания, ``hint`` — подсказка к заголовку «Как читается» (TD-FN-93 п. 5)."""

    page: str = ""


class ChangeSetting(CallbackData, prefix="set"):
    """Поставить настройке значение явно (не «переключить»): повторное нажатие старой кнопки
    ничего не ломает. ``value`` — ``true``/``false``, значение ``HowToRead``, минута суток или
    смещение от UTC в минутах (``off`` — выключить напоминание)."""

    name: str
    value: str


class Me(CallbackData, prefix="me"):
    """«🪪 Мой ID» — псевдоним ученика, как /me."""


class Watch(CallbackData, prefix="watch"):
    """«🎬 Как произносить» (FR-56, ADR-0074): ``v`` — ключ ролика; ``src`` — откуда (card, after,
    breakdown, sheet — ``from`` в журнале ``video_played``); ``item_id`` — карточка, ``letter`` —
    буква шпаргалки."""

    v: str
    src: str
    item_id: str = ""
    letter: str = ""


class SuraList(CallbackData, prefix="suras"):
    """Список сур для чтения наизусть (FR-59, ADR-0076)."""


class SuraOpen(CallbackData, prefix="sura"):
    """Сура целиком: ``m`` = ``t`` — по тексту («📖 Вся сура»), ``m`` — наизусть (сначала текст)."""

    n: int
    m: str


class SuraErrors(CallbackData, prefix="suraerr"):
    """«📋 К ошибкам суры»: снова список аятов с ошибками последнего чтения суры ``n``."""

    n: int


class SuraReady(CallbackData, prefix="suraok"):
    """«Готов» в чтении наизусть: текст скрывается, ждём голосовое."""

    n: int


class HomeGo(CallbackData, prefix="hgo"):
    """«▶ Начать / Продолжить» из виджета главной (ADR-0091): бот сам решает, куда — как кнопка."""


class LetterOpen(CallbackData, prefix="lt"):
    """Буква на карте виджета главной: ``i`` — место в таблице алфавита (с. 10), 0–27."""

    i: int
