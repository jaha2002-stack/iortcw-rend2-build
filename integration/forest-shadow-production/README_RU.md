# DarkWolf Rend2 · Forest Shadow Footprint V2 · Clean Production Win64

В выпуск перенесён Win64-рендерер, проверенный на Forest. При фиксации каскадов 0–2 граница тени у ног перестала смещаться во время прохода к склону. Тени персонажей по-прежнему обновляются. [Принятый Run 50011927209](https://github.com/jaha2002-stack/iortcw-rend2-build/actions/runs/50011927209)

## Установка и включение

1. Распакуй ZIP в отдельную папку и перенеси игровые ресурсы и нужные моды в `Main`. Запусти привычный `RUN_DARKWOLF_*.bat`.
2. На Forest в начале нужного участка выполни `/exec DW_FOREST_SHADOW_FIX_ON.cfg`. Конфиг включает проверенную комбинацию `r_dwForestShadowTransition 1`, `r_dwForestShadowStableGrid 1` и `r_dwForestShadowFixedFootprint 2`. Для неё требуются `r_forceSun 1`, `r_shadowFilter 4` или выше и включённые каскады (`r_shadowCascadeZFar` больше нуля).
3. Для возврата к штатному режиму выполни `/exec DW_FOREST_SHADOW_FIX_OFF.cfg`. Чтобы закрепить область в новом месте, выполни `OFF` и затем `ON` после следующего кадра.

Область фиксируется в положении камеры на момент включения. При удалении от неё возрастает вклад дальней карты, поэтому конфиг включается вручную на нужном участке. Игровая приёмка охватывает проход к склону.

Выпуск сохраняет параметры запуска и PK3 предыдущего Clean Production. Из существующих файлов игры изменён только `renderer_sp_rend2_x64.dll`. Сверены исходники, Win64-бинарники и контрольные суммы. [Предыдущий Clean Production Run 49753711727](https://github.com/jaha2002-stack/iortcw-rend2-build/actions/runs/49753711727)
