# Признаки ИИ-текста: сводный каталог

Собрано 2026-11-28. Это рабочая шпаргалка для вычитки, а не источник для диссертации:
в `sources.md` ничего не занесено.

**Как читать.** Ни один признак по отдельности ничего не доказывает. Смотрят на
плотность: много разных признаков в одном тексте. Исключение — раздел 1 (технические
следы). Набор признаков меняется с каждым поколением моделей.

Метки: **[ВП-en]** и **[ВП-ru]** — эссе Википедии; **[G]** — Graphite (отраслевое
исследование, без рецензирования); **[R]** — Reinhart и др., PNAS 2025; **[K]** — Kobak и
др., Science Advances 2025; **[Ru]** — Russell и др., ACL 2025; **[Хабр]**, **[Правмир]**;
**[набл.]** — наблюдение ассистента без источника, проверяйте.

---

## 1. Технические следы (почти прямая улика)

### Реплики чат-бота, вставленные вместе с текстом [ВП-en, ВП-ru]
- I hope this helps · Of course! · Certainly! · You're absolutely right! · Would you like… ·
  is there anything else · let me know · here is a… · more detailed breakdown
- Я надеюсь, это помогло · Конечно · Безусловно · Вы абсолютно правы · Если хотите
  спросить что-то ещё, дайте мне знать · Сообщите мне · более подробный анализ
- «Вот черновик статьи в стиле Википедии» и советы «проверьте перед публикацией»

### Старые отказы и оговорки о знаниях [ВП-en]
- As an AI language model · I cannot offer medical advice, but… · I'm sorry
- Up to my last training update · as of my last knowledge update
- На момент моего обучения · по состоянию на момент обновления моей базы данных

### Незаполненные заготовки [ВП-en]
- `[Your Name]`, `[Describe the specific section…]`, `[Year]`, «(Add your URL here)»
- даты `2025-XX-XX`; ссылки `INSERT_SOURCE_URL_30`, `PASTE_..._HERE`, `example.com/source1`
- комментарии вида `<!-- Add if available with citation -->`

### Служебный мусор интерфейсов [ВП-en, подстраница Markup]
| Откуда | Что остаётся в тексте |
|---|---|
| ChatGPT | `contentReference[oaicite:1]`, `oai_citation`, `turn0search0`, `turn0image0`, `attributableIndex`, `+1` |
| Gemini | `[cite: 1]`, `[span_1](start_span)` |
| Grok | `grok_card`, `grok_render_citation_card_json` |
| DeepSeek | `【85†L261-269】` |
| Perplexity | `[attached_file:1]`, `ppl-ai-file-upload` |
| не определено | `:::writing` |

### Метки в ссылках [ВП-en]
`utm_source=chatgpt.com`, `utm_source=openai`, `utm_source=copilot.com`,
`referrer=grok.com`. Доказывает, что ботом искали ссылку, но не что он писал текст.

### Markdown там, где его не должно быть [ВП-en, ВП-ru]
`**жирный**`, `## заголовок`, `---`, тройные обратные кавычки, `[текст](url)`.

---

## 2. Ссылки и факты
- Несколько мёртвых ссылок, которых нет и в веб-архиве.
- DOI или ISBN с неверной контрольной суммой, не открываются.
- DOI настоящий, но ведёт на другую статью.
- Книга существует, но без страницы, или на странице этого нет.
- Автор «опубликовал» работу после своей смерти.
- Объявленные, но не использованные сноски; символ `↩` у сносок.
- Старая `access-date` (признак ранних моделей).
- Ссылка на существующий источник, в котором нет приписанного ему утверждения.

---

## 3. Содержание

### 3.1 Раздувание значимости [ВП-en, ВП-ru]
- EN: stands/serves as · is a testament/reminder · a crucial/pivotal/vital/significant/key
  role/moment · underscores/highlights its importance · reflects broader · symbolizing its
  enduring/lasting · contributing to the · setting the stage for · marking/shaping the ·
  represents a shift · key turning point · evolving landscape · focal point · indelible mark ·
  deeply rooted
- RU: выступает/служит напоминанием · играет важную/ключевую роль · подчёркивает его
  важность · символизирует длительное влияние · поворотный момент · неизгладимый след
- Оговорка «хотя это малоизвестно…», а следом всё равно рассказ о важности.
- В биологии: рассуждения об экосистеме и охране вида, о которых нет данных.
- Тема «сформировала дискуссии»: has shaped conversations/debate about.

### 3.2 Доказательство «заметности» [ВП-en, ВП-ru]
- independent coverage · local/national media outlets · trade publications · cited/featured/
  profiled in · освещался в нескольких национальных СМИ
- maintains an active social media presence
- «Базы данных / профиль / документы указывают, что…» (свежие модели, 2026)
- Источник называют прямо в тексте даже для очевидного факта.
- Раздел «Awards and recognition» / «Признание».

### 3.3 Поверхностный анализ в хвосте фразы [ВП-en, ВП-ru, R]
- …, highlighting / underscoring / emphasizing / ensuring / reflecting / symbolizing /
  contributing to / fostering / encompassing / enhancing …
- valuable insights · align/resonate with
- RU: …, подчёркивая / демонстрируя / отражая / усиливая / содействуя …
- Неодушевлённое «подчёркивает» и «выделяет»: факт сам делает вывод.
- Причастные обороты: у GPT-4o в 5,3 раза чаще, чем у людей [R].
- В русском ещё и висячий деепричастный оборот: «используя этот метод, результаты
  улучшаются» [ВП-ru].

### 3.4 Туманная связь [ВП-en]
in connection with · connected with · in association with · associated with ·
particularly/widely associated — вместо того чтобы назвать, какая именно связь.

### 3.5 Размытые ссылки на авторитет [ВП-en, ВП-ru]
- Industry reports · Observers have cited · Experts argue · Some critics argue
- Отраслевые отчёты · По словам экспертов · Некоторые критики утверждают · описывается как
- Один-два источника выданы за общее мнение; «such as» перед списком, который уже полный.

### 3.6 Концовка про трудности и будущее [ВП-en, ВП-ru]
Despite its…, faces several challenges · Despite these challenges · Future Outlook ·
Несмотря на успехи, X сталкивается с рядом проблем · Перспективы на будущее.

### 3.7 Резюме и выводы [ВП-en, ВП-ru, Правмир]
In summary · In conclusion · Overall · Подводя итог · В заключение · Вкратце · В целом.
Конспект в конце даже короткого ответа, абзац заканчивается пересказом самого себя.

### 3.8 Поучающие оговорки [ВП-en, ВП-ru]
it's important to note/remember · it is crucial to differentiate · may vary ·
важно отметить · стоит учесть · крайне важно отличать · может варьироваться.

### 3.9 Оговорки об источниках [ВП-en]
- 2024–2025: While specific details are limited… · not widely documented ·
  based on available information · maintains a low profile · далее догадка «вероятно…»
- с середины 2026: X should be treated as … rather than … · does not establish… ·
  should be distinguished from… · should not be confused with (признак слабее)

### 3.10 Рекламный тон (в основном 2023–2025) [ВП-en, ВП-ru]
boasts a · vibrant · rich · profound · showcasing · exemplifies · commitment to · natural
beauty · nestled · in the heart of · groundbreaking · renowned · diverse array ·
богатое культурное наследие · захватывающий дух · живописные пейзажи · расположенный
в самом сердце · может похвастаться · вековое наследие.

### 3.11 Потеря конкретики [ВП-en, ВП-ru]
Редкий точный факт заменён общей похвалой: «изобрёл сцепное устройство» → «совершил
революцию в промышленности». Нет примеров, цифр, личной позиции.

---

## 4. Лексика

### 4.1 Английские слова по поколениям [ВП-en]
| Период | Слова |
|---|---|
| 2023 – середина 2024 (GPT-4) | Additionally, boasts, bolstered, crucial, delve, emphasizing, enduring, garner, intricate, interplay, key, landscape, meticulously, pivotal, underscore, tapestry, testament, valuable, vibrant |
| середина 2024 – середина 2025 (GPT-4o) | align with, bolstered, crucial, emphasizing, enhance, enduring, fostering, highlighting, pivotal, showcasing, underscore, vibrant |
| середина 2025 – середина 2026 (GPT-5) | emphasizing, enhance, highlighting, showcasing, слова о «заметности» из 3.2 |
| с середины 2026 (GPT-6) | challenge, clearer, dependable, echoed, foster, leverage, matters, multifaceted, practical, prioritize, quietly, steady, universally |

Ещё в общем списке: deep dive, robust. Grok: causal, empirical, correlate, underscore.
«delve» с 2025 года почти исчезло.

### 4.2 Цифры из исследований
- Научные абстракты [K]: delves ×28, underscores ×13,8, showcasing ×10,7. Десять частых
  слов-маркеров: across, additionally, comprehensive, crucial, enhancing, exhibited,
  insights, notably, particularly, within. Две трети лишних «стилевых» слов — глаголы.
- GPT-4o против людей [R]: camaraderie ×162, tapestry ×155, intricate ×119,
  underscore ×107, unspoken ×102, amidst ×100, palpable ×95, solace ×95, fleeting ×84,
  unravel ×83. Llama: unease, palpable, pang, waft, grapple.
- Эксперты [Ru] называли ещё: delve/dive into, navigate, seamless, moreover.

### 4.3 Свежие модели, 2026 [G] — во сколько раз чаще людей
| Модель | Оценки | Переходы и связки | Контраст и «важность» |
|---|---|---|---|
| GPT-6 Astra | dependable ×59, practical ×26, meaningful ×13 | another dimension ×117, together these ×95 | the _ is not simply ×576, matters because ×357, rather than relying ×187, not simply ×157; without requiring ×70, without losing ×22; may provide (чаще, чем Claude) |
| Claude Opus 5 | deliberate ×26, steady ×6, measured ×4 | looking ahead ×33, what comes next ×28 | rather than merely ×160, matters because ×132, less like a _ and more like ×105, matters more than ×93 |
| Claude Opus 5.5 | dependable ×23, steady ×11, thoughtful ×9 | what comes next ×24 | this matters ×116, is more than a _ it ×98, why _ matters ×92 |
| Gemini 3.1 Pro | profound ×25, immense ×22, incredibly ×18, remarkably ×19 | ultimately this ×78, furthermore the ×43 | is not just a _ it is ×153, absolutely essential ×32, instead it is ×29; without sacrificing ×8 |

Opus 5.5 чаще, чем Opus 5, пишет «is genuinely» (×26) и «matters enormously» (×15).

### 4.4 Русские маркеры
- [Хабр], рост к 2015–2021 годам: «играет ключевую роль» ×4,3; «погрузимся» ×2,4; «в этой
  статье мы рассмотрим» ×2; «обеспечивает», «эффективный», «комплексный» ×1,6–1,7;
  «критически важный» ×3,8; «не просто X, а Y» ×4,3; «это не X — это Y» ×4,7.
  Ещё в списке: «в современном мире», «важно отметить», «ключевой».
- [Хабр], выросли в 2026: «честнее» ×9, «разумнее» ×7, «молча», «целиком»; также «ровно»,
  «формально», «сверьте», «прогнал», «лечится», «детерминированный», «проверяемый».
- [Правмир]: «здесь начинается самое интересное», «по делу и без воды», «состояние ума»,
  «особая философия», «менять парадигму», безусловное «да, вы полностью правы».
- [набл.]: «давайте разберёмся», «и это не случайно», «по сути», «если коротко», «спойлер»,
  «звучит знакомо?», «это про…», «открывает новые возможности», «выходит на новый
  уровень», «является» и «представляет собой» вместо тире, цепочки отглагольных
  существительных («осуществление внедрения»).

---

## 5. Грамматика и синтаксис
- Вместо is/are/has: serves as · stands as · marks · functions as · represents · boasts ·
  features · offers · refers to [ВП-en]. По-русски: выступает, служит, представляет собой.
- Номинализации в 1,5–2 раза чаще [R].
- Подлежащее-придаточное с that: ×2,6; пары однородных «X and Y»: ×1,9 [R].
- Пассив без деятеля, наоборот, реже (примерно вдвое у GPT-4o) [R].
- Мало простых «есть/имеет», мало «очень», «возможно», «склонен», мало смелых
  «лучший», «единственный», «первый» [ВП-en].
- Бот выбирает чопорный синоним: authored вместо wrote, relocated вместо moved,
  utilized вместо used, passed away вместо died [ВП-en].
- Синонимическая карусель вместо повтора: «художники → нонконформисты → они, творцы»
  (раннее поколение) [ВП-en, ВП-ru].
- Первая фраза определяет заголовок как термин: «„Список песен о Мексике“ — это…»,
  «X refers to…» [ВП-en, ВП-ru].

## 6. Риторические приёмы
- Not only… but also · It's not just X, it's Y · Не только…, но и…
- It's not X, it's Y · No X, no Y, just Z · Не X, не Y, а Z
- Y rather than X (особенно часто в 2026)
- Контраст через два предложения: опровергает мнение, которого никто не высказывал.
- Правило трёх: три прилагательных, три коротких оборота [ВП-en, ВП-ru, Ru].
- Ложный диапазон «от… до…» между несвязанными вещами [ВП-ru].
- «Без потери X», «не жертвуя Y»: without losing / sacrificing / compromising [G].
- Объявление важности: this matters, вот почему это важно [G].
- Парцелляция: «Без объяснений. Без контекста.» [Правмир, Хабр]
- Интрига-переход и ударная короткая фраза в конце абзаца [Правмир, набл.]
- Вопрос самому себе и ответ: «Результат? Впечатляющий.» [набл.]

## 7. Оформление и пунктуация
- Заголовки С Заглавной Каждого Слова.
- Лишний жирный; список вида «**Термин:** пояснение» [ВП-en, ВП-ru, Хабр].
- Эмодзи перед заголовками и пунктами.
- Таблица там, где хватило бы фразы.
- Заголовок первого уровня с названием статьи, пропуск уровней, заголовок без текста
  под ним, `---` между разделами.
- Заголовки «Проблема: …», стрелки «→», знаки ≈ ≤ ≥ × в обычном тексте [Хабр].
- Фигурные кавычки “ ” ’ там, где пишут прямые. Слабый признак: их ставят Word и macOS;
  Claude и Gemini их обычно не используют.
- Нумерованный список в ответ на простой вопрос [Правмир].
- **Длинное тире — устаревший признак.** Работал в 2022–2026. К осени 2026 Opus 5.5
  почти не ставит его (0,015 на 1000 слов против 2,92 у Opus 5), GPT-6 Astra — в 8 раз
  реже людей [G]. В русском тире нормативно.
- Новые следы: почти одни точки и запятые, предложения по 8–20 слов [ВП-en].
- Почти нет восклицательных знаков: у людей их в 100 с лишним раз больше [G].

## 8. Ритм и «статистика»
- Все предложения и абзацы похожей длины; люди пишут разнообразнее.
- Разброс стиля у людей выше, у моделей текст однороднее.
- Сложная лексика при менее сложном синтаксисе и хуже связности (абстракты arXiv).
- Резкая смена стиля автора по сравнению с тем, что он писал до ноября 2022 [ВП-en].

## 9. Переписка, комментарии, описания правок [ВП-en]
- Тон службы поддержки: «я внимательно изучил», извинения «за возможные неудобства»,
  «укажите конкретные проблемы, и я их исправлю».
- Выдуманные правила и сокращения правил.
- Длинный комментарий с подзаголовками.
- Описание правки как отчёт: ensured · refined · enhanced · streamlined · neutral tone ·
  verifiability · while preserving… · added sourced content · addressed reviewer feedback.
- Перечень изменённых параметров и «заметка для рецензента» о соответствии правилам.
- Шаблонная страница «Welcome! / About Me / Let's Connect!» с эмодзи.

---

## 9а. Форумы и разборы пользователей (проверено 2026-11-28)
Reddit инструмент не открыл. Это мнения участников и блогов, без проверки.

- **Hacker News** ([load-bearing](https://news.ycombinator.com/item?id=48905248),
  [словарь Claude](https://news.ycombinator.com/item?id=49461817)): load-bearing, the honest take,
  quietly, plainly, genuine/honestly, key insight, root cause, push back, seam, «X, not Y».
  Возражения там же: слова употребляли и до LLM, выдаёт частота.
- **[memo.d.foundation](https://memo.d.foundation/ai-writing-tells)**: поправляющее отрицание,
  правило трёх, ударная короткая фраза в конце, ровный ритм.
- **vc.ru** ([пост](https://vc.ru/ai/2625272-kak-raspoznat-tekst-napisannyi-chatgpt),
  [про дипломы](https://vc.ru/ai/2902090-priznaki-ii-teksta-v-diplome)): «это не про это», тройное
  «без…», искусственные составные прилагательные, «осуществление взаимодействия», «проведение
  анализа», «являясь ключевым…», «в условиях динамично развивающейся среды», «в эпоху
  информационного шума», «вот здесь начинается самое интересное».
- **[Блог Антиплагиата](https://antiplagiat.ru/blog/raspoznavanie-ii/)** (2024, продавец
  детектора): «представляют собой совокупность», «многие исследователи пишут о…», «существует ряд
  исследований», почти дословные повторы, «Сгенерировать ответ заново».

---

## 10. Что НЕ работает [ВП-en, Ru, Правмир]
- Безупречная грамматика (эксперты считают, что люди ошибаются чаще, но это не улика).
- «Сухой» или «академичный» стиль в целом: работают только конкретные слова.
- Смесь разговорного и официального.
- Отдельные «кроме того», «следовательно».
- Отсутствие источников.
- Буква «ё», аккуратная пунктуация, одно тире.
- Редкие и «умные» слова: неспециалисты ошибаются именно на этом.

## 11. Насколько этому можно верить
- Частые пользователи LLM узнают ИИ-тексты хорошо: большинство из пяти ошиблось в 1 из
  300 статей, обычные читатели — около случайного [Ru]. Выборка мала, модели 2024 года.
- В шести экспериментах (4600 участников) люди не отличали ИИ-самопрезентации и
  опирались на ложные приметы (Jakesch и др., PNAS 2023).
- Детекторы чаще ложно обвиняют тех, кто пишет не на родном языке (Liang и др., 2023).
  Это прямо касается английского текста русскоязычного автора.
- Часть «ИИ-слов» росла и до ChatGPT (Matsui, 2025).
- [Хабр] измеряет язык корпуса, а не авторство отдельного текста.
- Английская Википедия предупреждает: если просто убрать приметы, проблема останется,
  а заметить её станет труднее. Чинить надо факты, источники и позицию автора.

## Источники
Википедия: [en](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing),
[en/Style](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing/Style),
[en/Markup](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing/Markup),
[ru](https://ru.wikipedia.org/wiki/Википедия:Признаки_сгенерированности_текста).

Исследования:
[Kobak 2025](https://consensus.app/papers/details/w:9eeaed87-4157-43e0-8f79-6da38e5584cb/?utm_source=claude_code) ([arXiv](https://arxiv.org/abs/2406.07016)) ·
[Reinhart 2025](https://consensus.app/papers/details/w:56a560ad-c0c4-4339-b080-5357b3c807dc/?utm_source=claude_code) ([arXiv](https://arxiv.org/abs/2410.16107), цифры из препринта) ·
[Russell 2025](https://consensus.app/papers/details/w:419885ed-e4d7-463b-ba6f-e02f15637c34/?utm_source=claude_code) ·
[Juzek 2024](https://consensus.app/papers/details/w:ef8eee4b-06c0-46cc-bc1a-e731d7a9147c/?utm_source=claude_code) ·
[Liang 2023](https://consensus.app/papers/details/w:72630315-3806-4011-8909-d30ef8968c8a/?utm_source=claude_code) ·
[Jakesch 2023](https://consensus.app/papers/details/w:0b29695a-e4ed-416a-8cd7-6f4861bca18d/?utm_source=claude_code) ·
[Matsui 2025](https://consensus.app/papers/details/w:51a8c0a6-131e-4c43-a993-4b85efea9274/?utm_source=claude_code) ·
[Bao 2025](https://consensus.app/papers/details/w:4b6033c6-0d07-4ba5-ae07-0f88a6cfc218/?utm_source=claude_code) ·
[Zanotto 2025](https://consensus.app/papers/details/w:4bc34b98-a598-437b-bf5c-eaa1a9d49252/?utm_source=claude_code)

Прочее: [Graphite: AI tells](https://graphite.io/research/ai-tells),
[обновление про Opus 5.5](https://graphite.io/research/ai-tells-opus-5-5-update),
[Хабр, 450 тысяч публикаций](https://habr.com/ru/articles/1111438/),
[Правмир](https://www.pravmir.ru/eto-tochno-pisala-nejroset-kak-raspoznat-iskusstvennyj-intellekt-v-tekste/).
