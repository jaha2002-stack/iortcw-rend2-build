# V0 — аудит материалов DarkWolf Rend2

База — Clean Production [48968270482](https://github.com/jaha2002-stack/iortcw-rend2-build/actions/runs/48968270482), коммит `525801209a94196a1ff7051175147f4212f8acfe`. Промоушен сохранил принятый Win64 runtime теста [48966761637](https://github.com/jaha2002-stack/iortcw-rend2-build/actions/runs/48966761637). [Идентификаторы и SHA-256](AMF_BASELINE.json).

## Главный вывод

При `r_pbr 0` classic LightAll умеет загружать авторские normal/height и specular/gloss карты, использует MAT-1 для подходящих материалов и отдельно рассчитывает отражения REF-1. В доступной Escape1 эти возможности почти нечем проверить. Ни один из 215 зарегистрированных stages не получил normal/height или specular-карту, а BSP этой копии вообще лишён lightmap payload. MAT-1 при этом может записать числовой отклик даже без specular image. Для V1 первым делом надо определить по полному набору игры, какие поверхности реально отрисовываются через LightAll, какие отклики уже задаёт автор и где материал действительно остался без карты.

В этой базе `r_parallaxMapping 2` при `r_pbr 0` допускает legacy relief на подходящем stage. POM V3.2 привязан к `r_pbr >= 3`. Глобальный `r_genNormalMaps 1` затрагивает путь загрузки diffuse. Эти cvars не подходят для изолированной проверки нового рельефа.

## Происхождение и запуск

- Promotion workflow `.github/workflows/DW_NORWAY_RAILING_FOG_CLEAN_PRODUCTION.yml` проверяет успешность предыдущей Production и принятого теста, накладывает `integration/norway-railing-fog/renderer.patch` к проверенному предыдущему Exact Source и упаковывает принятые бинарники. Все 30 файлов runtime совпали с тестом. Относительно предыдущей Production среди файлов runtime изменился только Rend2 DLL.
- Win64 тест собран на `ubuntu-24.04` через MinGW-w64 x86-64 POSIX GCC/G++, make и windres по `.github/workflows/DW_NORWAY_RAILING_FOG_WIN64.yml`. `PLATFORM=mingw32 ARCH=x86_64 BUILD_CLIENT=1 BUILD_SERVER=0 BUILD_GAME_SO=1 BUILD_GAME_QVM=0 BUILD_BASEGAME=1 BUILD_RENDERER_REND2=1 USE_RENDERER_DLOPEN=1`. Promotion повторно не компилирует. Точная версия пакетов Windows toolchain отдельно не установлена.
- Clean BAT выбирают `fs_basepath` из корня игры и `cl_renderer=rend2`, `r_renderer=rend2`. Win64 DLL в архиве называется `renderer_sp_rend2_x64.dll`. Точный загруженный модуль и полный список PK3 на ПК фиксируются по обычному запуску владельца.
- Texture Material Final запускает профиль `DW_TM_Fidelity_FINAL_Clean_Home` и выполняет `DW_SEPTEMBER_FOURWEEK_VISUAL_BASE.cfg` при инициализации профиля. September использует отдельный `DW_September_FourWeek_Home`. IFLC допускает свой профиль и повторное использование совместимого профиля. В IFLC при первом старте цепочка CFG проходит через September, Sun3 Fire E, IFLC FireVol и IFLC V11. `DW_PBR32_PHYSICAL_RELIEF_POM.cfg` поставляется отдельно. Значения в `wolfconfig.cfg`, порядок `exec` и защёлкнутые cvars влияют на результат после `vid_restart`.
- `SP/code/qcommon/files.c:3324–3410,3698+` формирует filesystem search paths. В SP исключаются `mp_*`, `sp_*` участвуют в спецсортировке. Каждый следующий зарегистрированный путь помещается в голову списка. Фактические приоритеты фиксировать выводом `path` того же запуска. Имена файлов в PK3 сами по себе не доказывают, что выбран именно этот пакет.

| Настройка | Default регистрации | Подтверждённый источник effective |
|---|---|---|
| `r_pbr`, `r_glossType` | 0, 1 | Linux Escape1 0, 1 |
| `r_normalMapping`, `r_specularMapping`, `r_deluxeMapping` | 1, 1, 1 | Linux 1, 1, 1 |
| `r_parallaxMapping`, `r_parallaxMapShadows`, `r_genNormalMaps` | 0, 0, 0 | Linux 0, 0, 0 |
| `r_dwMaterialFidelity`, `r_dwTextureFidelity`, `r_cubeMapping` | 1, 1, 1 | Linux 1, 1, 1 |
| MAT-1 fallback, REF-1 reflections, маски | 1, 1, 10 и 10 | Linux, подтверждены четыре значения |
| `r_externalGLSL`, HDR, Bloom, SSGI, postprocess | 0, 1, 1, 1, 1 | Linux, подтверждены пять значений |
| `r_volumetricSunMode`, `r_volumetricLocalMode` | 1, 5 | Linux 1, 5 |
| `r_dwSunRaysGpuQuery`, `r_flareGpuVisibility`, `r_dwFlareFrameErrors` | См. `tr_init.c` | Production BAT передаёт 1, 2, 4 |
| `r_dwWorldDirectCapture`, `r_dwPointDirectCapture` | 0, 0 | Production BAT передаёт 1, 1, Linux воспроизводит оба |
| MSAA | 4 | Linux: 4 запрошено, 4 выделено |

Показания Windows из профиля владельца ожидаются. Linux smoke напрямую задал ограниченный набор параметров из [скрипта](../../integration/amf-audit/smoke.py) для запуска на Mesa.

## Путь CPU → GPU

Все номера ниже относятся к Exact Source с путями от `SP/code/rend2/`.

| Стадия | Где | Проверенный контракт |
|---|---|---|
| Карта | `tr_bsp.c:208+`, `3017–3024` | Baked lightmaps загружаются до поверхностей. Deluxe предполагается при нескольких изображениях и отсутствии нечётных индексов. Пустой lump завершает загрузку. Индекс из BSP и `*white` не доказывают присутствие baked карты. |
| Скрипт и регистрация | `tr_shader.c:634`, `1981`, `3952`, `4298`, `4926` | `ParseStage` и `ParseShader` читают скрипты. `R_FindShaderEx` при отсутствии скрипта строит stages с учётом lightmap index. `FinishShader` применяет `CollapseStagesToGLSL` к допустимым комбинациям. Cutout, fog, blend и специальные stages имеют собственные условия. |
| Класс и отклик | `tr_shader.c:2641–2883`, `2981–3048` | MAT-0 хранит класс из `surfaceFlags`, оценки имени и итоговый класс. Сильное имя может уточнять surface hint, слабое заполняет UNKNOWN. Девять классов — UNKNOWN, MINERAL, WOOD, METAL, GLASS, ORGANIC, SNOW, FABRIC, CERAMIC. MAT-1 применяет числовой fallback к MINERAL/METAL (маска 10), если происхождение specular fallback и отсутствует явный отклик. |
| Выбор карт | `tr_shader.c:3074–3173` | Приоритет у явных stage-карт. Для подходящего LightAll при отсутствии явной normal пробуются `_nh`, затем `_n`. В classic и PBR1 используется `_s`. Автопоиск `_orm` раньше `_s` включается при PBR2/3. После разрешения provenance применяется MAT-1. |
| Обработка images | `tr_image.c:458–550`, `1345`, `1423`, `1695–1818`, `2148–2239`, `2560–2720` | Normal mips обрабатывают вектор и height отдельно, packed ORM проходит data mip path. Формат высоты зависит от наличия alpha, режима parallax, swizzle и формата загрузки. `SampleDepth` читает `1 - R` после swizzle либо `1 - A` без него. Одинаковое имя переиспользует image даже при предупреждении о разных flags. |
| Генерация и fidelity | `tr_shader.c:805,852,4374`, `tr_image.c:2609–2712`, `tr_glsl.c:1333+`, `glsl/lightall_fp.glsl:1084+` | Автопуть моделей может запрашивать normal при `r_dwMaterialFidelity 1`, даже когда глобальная генерация выключена. При синтезе normal существующий код осветляет исходный diffuse-буфер через YCoCgA. Усреднение specular по производным в этой ветке GLSL ориентировано на анимируемые vertex/bone permutations. |
| Выбор программы | `tr_glsl.c:380–397`, `462–510`, `702+`, `1310–1484` | GLSL встроен в DLL. Внешний источник выбирается по `r_externalGLSL`, при отсутствии файла используется встроенный текст. Ошибка компиляции/линковки может сорвать запуск. `USE_PARALLAXMAP` требует подходящего LightAll и исключает анимированные permutations. Advanced POM дополнительно требует `r_parallaxMapping > 1` и PBR3. |
| Основной draw | `tr_shade.c:2762+`, `1938+`, `2400–2413`, `2520–2557` | `RB_StageIteratorGeneric` → `RB_IterateStagesGeneric`. `u_NormalScale` и `u_SpecularScale` загружаются отдельно от привязки карт. `u_EnableTextures` управляет читаемыми normal/deluxe/specular/cubemap входами. REF-1 ограничивает cubemap вклад существующей маской и собственным scale (строки 59–104). |
| Forward point light | `tr_shade.c:899+`, `945+`, `1049–1095`, `2978+` | Отдельный `ForwardDlight` использует LightAll permutation для light vector. Условие содержит один непрозрачный LightAll stage и параметры динамического света. Этот проход передаёт scales и привязывает карты, использует точечные тени, снимает sun-shadow bit и очищает неприменимые environment uniforms. Есть отдельный путь `ProjectDlightTexture`. |
| Суммирование света | `tr_glsl.c:1410–1421`, `glsl/lightall_fp.glsl:783,930,1090–1257` | `USE_CUBEMAP` и compile define `r_deluxeSpecular` исключают друг друга на данном выборе permutation. Прямой и отражённый specular имеют разные условия. Primary light под `SHADOWMAP_MODULATE` тоже может дать specular. Advanced parallax UV и две точки self-shadow имеют отдельные условия, self-shadow по умолчанию выключен. |

Формат Classic `_s` передаёт RGB reflectance/F0 и A gloss при `r_glossType 1`. PBR1 использует R gloss и G metalness. Packed ORM PBR2/3 использует R AO, G roughness, B metallic. PBR2 BSP relight меняет вклад diffuse для отдельных lighting веток, поэтому переключение всего режима влияет на итоговую картинку. Переиспользовать обработку author maps и MAT-1 / REF-1 по отдельности.

## Результаты регистрации

- Доступная Escape1 содержит 15 321 BSP surface references, из них 13 719 world model 0 и 1 602 inline. Запросили 172 имени. Получили 215 зарегистрированных stages, 168 LightAll stages у 141 имени. В 44 stages в lightmap slot стоит `*white`. Измерение не различает все варианты регистрации одного имени и не считает draw calls.
- Синтетические однотонные карты одновременно присутствовали как `_n`, `_nh`, `_s` и `_orm`. При implicit model stage во всех четырёх режимах выбрана `_nh`. Режимы 0/1 выбрали `_s`, 2/3 — `_orm`. После late assignment в `tr_shader.c:3504–3517` для `CGEN_LIGHTING_DIFFUSE` индекс stage равен `0x2` и parallax bit отсутствует. У отдельного явного `rgbGen vertexLit` stage сохранён `0x13` во всех четырёх режимах, причём POM V3.2 marker активен только при PBR3. Это проверка зарегистрированных stages и компиляции, с отдельным визуальным тестом POM впереди.
- В `r_pbrMaterialAudit` поле `orm` — фактическое имя specular slot. Формат различается по `packedORM`. `heightAlpha` отражает тип NormalHeight и сам по себе не подтверждает корректную высоту, mip chain и активное смещение на draw. Production `tr_init.c:1833–1839` привязывает `r_materialDebug`, `r_materialTrace`, `r_materialTraceFilter` к выключенной диагностике. `r_pbrMaterialAudit` остаётся доступной для именованных материалов.

## Защищённые зависимости и порядок работы

1. Сохранить классификацию, explicit/auto priority и scales. MAT-1 и REF-1 читают общий класс, поэтому правка классификатора может сдвинуть одновременно блики и отражения. Не расширять маски без отдельной проверки.
2. Зафиксировать diffuse и alpha до будущего эксперимента World Normal. Генерировать из неизменяемой копии и только после проверки отсутствия authored normal. Для нового пути использовать однозначный ключ с режимом обработки и идентичностью исходника. Проверить отдельные GPU форматы, swizzle и mip chain. Оставить существующую генерацию для моделей в её текущем scope.
3. Изолировать `stages` геометрии от passes для cutout, decals, UI, sky, воды, стекла и частиц. Принятая защита Norway в `tr_shade.c:2190+` фильтрует узкий fog/material путь. Renders на cubemap/shadow FBO и локальные/солнечные объёмы зависят от текущего coverage геометрии и буфера depth. Тесты должны проверять оба при фильтрации материалов.
4. `tr_backend.c:10573–10860` ведёт resolve, AO/SSGI, подготовку Bloom, SunVol, LocalVol/fire, tone map, Bloom composite, Sun Rays и финальную обработку. В текущем V0 не требуется менять shadow maps, volumetric, SSR/planar, AA или HDR. Для последующих V2–V5 любые изменения в этих зависимостях требуют отдельного измерения и ставки на обратимый gate.
5. Первым контрольным V1 взять одно сохранение Escape1 с каменной поверхностью и металлической деталью. Сначала `path`, `gfxinfo`, `viewpos` и `r_pbrMaterialAudit <shader>` для двух фактических материалов при обычном `r_pbr 0`. Сопоставить найденное с офлайн BSP/PK3 приоритетом. После этого определить нужные поля bounded export из уже существующих stages и draw site. Начинать визуальный пилот рельефа имеет смысл с нескольких непрозрачных каменных/кирпичных материалов, где подтверждено отсутствие применяемой normal. Для металла отдельно оценить классический `_s` и уже работающий REF-1.
