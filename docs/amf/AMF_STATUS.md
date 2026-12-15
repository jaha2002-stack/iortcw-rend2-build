# DarkWolf Rend2 — AMF V0

**Аудит V0 завершён. Аппаратная проверка — `WAITING_FOR_HARDWARE_VALIDATION`.** База 48968270482. Ветка содержит отчёт, два скрипта для инвентаризации и запуска контроля и результаты проверки. Движок и Production релиз остались в принятом состоянии.

| Материал | Содержание |
|---|---|
| [AMF_CODE_AUDIT.md](AMF_CODE_AUDIT.md) | Происхождение runtime, конфиги, Classic LightAll, material class, карты, formats, uniforms, защищённые зависимости |
| [AMF_BASELINE.json](AMF_BASELINE.json) | Хеши и статус каждой среды, значения cvars, данные Linux smoke, отдельно старые замеры Windows |
| [AMF_MATERIAL_INVENTORY.tsv](AMF_MATERIAL_INVENTORY.tsv), [инвентаризация](AMF_INVENTORY_SUMMARY.json) | Офлайн BSP references и наличие файлов-кандидатов в доступной Escape1 |
| [AMF_RUNTIME_SAMPLE.tsv](AMF_RUNTIME_SAMPLE.tsv) | Зарегистрированные stages при `r_pbr 0` |
| [AMF_ACCEPTANCE_LEDGER.md](AMF_ACCEPTANCE_LEDGER.md) | Проверки, результаты, ресурсы и лицензии |
| [AMF_REGRESSION_MATRIX.md](AMF_REGRESSION_MATRIX.md) | Все 29 сценариев приёмки с текущими статусами |
| [AMF_PERFORMANCE.md](AMF_PERFORMANCE.md) | План измерений владельца на Windows |

## Пилот V2A

[Пилот шкафчиков и аппаратный вывод](AMF_V2A_LOCKERS.md) · [A/B для деревянной столешницы](AMF_V2A_WOOD.md).

## Воспроизведение

Exact Source и ZIP берутся из [Clean Production](https://github.com/jaha2002-stack/iortcw-rend2-build/releases/tag/darkwolf-norway-railing-fog-clean-production-20261212). Для рабочего дерева `EXACT` проверить `sha256sum --quiet -c SOURCE_SHA256SUMS.txt` из его корня. В примере `ASSET_MAIN` — локальная папка loose ресурсов Escape1. Скрипт инвентаризации анализирует файлы непосредственно на диске. Имена PK3 указывает отдельно, их содержимое скрипт на V0 не сканирует. Для smoke нужны локальные Escape1 BSP/AAS, loose ресурсы и SDL с поддержкой offscreen OpenGL.

```bash
make -C "$EXACT/SP" -j3 release \
  VERSION=1.51d-SP_DarkWolf-Lamp-Control-V12-Exact-Visible \
  BUILD_CLIENT=1 BUILD_SERVER=0 BUILD_GAME_SO=1 BUILD_GAME_QVM=0 \
  BUILD_RENDERER_REND2=1 SDL_LIBS=-l:libSDL2-2.0.so.0

python3 integration/amf-audit/inventory.py "$ASSET_MAIN" "$AUDIT_OUT"
python3 integration/amf-audit/smoke.py \
  "$EXACT/SP/build/release-linux-x86_64" "$ASSET_MAIN" "$AUDIT_OUT/captures" \
  "$AUDIT_OUT/AMF_MATERIAL_INVENTORY.tsv"
python3 integration/amf-audit/inventory.py "$ASSET_MAIN" "$AUDIT_OUT" \
  --log "$AUDIT_OUT/captures/pbr0.log"
```

Для синтетического сравнения повторить smoke с `--synthetic --pbr N` для N=0,1,2,3. Запуск использует отдельный профиль, устанавливает один локальный cubemap, уменьшенные контрольные размеры cubemap и shadow map и отключает звук. Дополнять матрицу после записи полного игрового комплекта. До V2 минимальная цель V1 — получить проверяемую пригодность нескольких материалов в обычном профиле пользователя, начиная с уже существующей команды аудита по имени.
