# DarkWolf Rend2 AMF V3A.1 — Independent Physical Relief

Тестовый Win64 для каменной кладки в Escape1. Уменьшено растяжение рисунка возле швов, обнаруженное в первом V3A. База — Norway Railing Fog Clean Production, Run 48968270482.

1. Распакуй ZIP в отдельную папку. Скопируй игровые ресурсы из текущей установки в `Main`. Чтобы взять настройки и сохранения, скопируй свой `DW_Unified_Clean_Home` в папку теста под именем `DW_AMF_RELIEF_Home`.
2. Запусти `RUN_DARKWOLF_AMF_RELIEF.bat`. Он устанавливает новую карту нормалей и высот в тестовый профиль и запускает игру со штатным материалом. Для сравнения используй свой прежний `cathedrale_c06dm.tga` 2048×2048 и `r_pbr 0` с `r_normalMapping 1`.
3. Загрузи сохранение в Escape1. Найди стену `textures/cathedrale_wall/cathedrale_c06dm` по `/dw_tex_pick`. Подойди на расстояние примерно 40–90 игровых единиц и посмотри вдоль швов под углом.
4. Сравни один ракурс с `/exec DW_AMF_RELIEF_OFF.cfg` и `/exec DW_AMF_RELIEF_LOW.cfg`. Оба режима используют одну карту нормалей. Low добавляет смещение по высоте. Затем проверь швы в движении с Low, особенно у факела на близком ракурсе из первого теста. Для сравнения качества можно использовать `/exec DW_AMF_RELIEF_BALANCED.cfg`.

Конфиги выполняют `vid_restart`. Если режим визуально выглядит одинаково, выполни `/exec DW_AMF_RELIEF_LOG.cfg`. Он запишет `DW_AMF_RELIEF_Home\Main\amf-independent-pom.txt`. Признаки работы Low — `AMF_RELIEF_ASSET`, `AMF_RELIEF_DRAW pass=world` и `[AMF_RELIEF_AUDIT] independent=1 mode=1`.

Для сравнения со штатным материалом выполни `/exec DW_AMF_RELIEF_STOCK.cfg`. Пакет рельефа содержит только новую карту нормалей и высот для указанного материала. Тестовый профиль можно убрать вместе с папкой теста.
