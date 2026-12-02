"""Promote exact accepted V3B.2; no recompilation or config changes."""
import json, os, sys, shutil
from pathlib import Path
sys.path.insert(0,'integration/localvol-production')
from prepare import digest, unpack, checksum_index, write_zip, inspect_configs, RUNTIME_SUFFIXES, VOLUMETRIC_SHADERS
TEST=46873429408
BASE=46628727827
TEST_SHA='461cf31937d5baa547fbf7cc083b4f3fefc1ed50'
BASE_SHA='6623a647b9bbdca2fb0efbf5b14529aa30f16098'
test_path=Path('accepted/DarkWolf_Rend2_Advanced_Water_V3B_2_Test_Win64.zip')
source_path=Path('accepted/DarkWolf_Rend2_Advanced_Water_V3B_2_Exact_Source.tar.gz')
base_path=Path('incoming/base.zip')
test=unpack(test_path); base=unpack(base_path)
for files in (test,base):
    assert files['SHA256SUMS.txt']==checksum_index({n:d for n,d in files.items() if n!='SHA256SUMS.txt'})
manifest_name='WATER_V3B_2_TEST_MANIFEST.json'
assert test[manifest_name]==Path('accepted',manifest_name).read_bytes()
m=json.loads(test[manifest_name]); b=json.loads(base['PRODUCTION_MANIFEST.json'])
assert m['milestone']=='V3B.2' and m['build_run']==TEST and m['build_commit']==TEST_SHA
assert m['base_run']==BASE and m['base_commit']==BASE_SHA
assert b['promotion_run']==BASE and b['promotion_commit']==BASE_SHA
assert m['base_zip_sha256']==digest(base_path.read_bytes())
assert test['docs/WATER_BASE_PRODUCTION_MANIFEST.json']==base['PRODUCTION_MANIFEST.json']
runtime={n:d for n,d in test.items() if Path(n).suffix.lower() in RUNTIME_SUFFIXES}
original={n:d for n,d in base.items() if Path(n).suffix.lower() in RUNTIME_SUFFIXES}
hashes={n:digest(d) for n,d in runtime.items()}
assert len(runtime)==len(original)==30 and runtime.keys()==original.keys()
assert hashes=={**m['unchanged_runtime_sha256'],**m['changed_runtime_sha256']}
assert b['runtime_files_sha256']=={n:digest(d) for n,d in original.items()}
module='renderer_sp_rend2_x64.dll'
assert {n for n,d in runtime.items() if d!=original[n]}=={module}==set(m['changed_runtime_files'])
for n,info in m['binary_and_import_audit'].items():
    assert hashes[n]==info['sha256']
inspect_configs(runtime)
base_meta={'SHA256SUMS.txt','PRODUCTION_MANIFEST.json','PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md','README_RU.md','CHANGELOG_RU.md'}
for n,d in base.items():
    if n not in base_meta and n!=module:
        assert test[n]==d,n
assert set(test)-set(base)<={manifest_name,'docs/WATER_BASE_PRODUCTION_MANIFEST.json'}
src=Path('source'); base_src=Path('base-source')
index=(src/'SOURCE_SHA256SUMS.txt').read_bytes()
base_index=(base_src/'SOURCE_SHA256SUMS.txt').read_bytes()
assert digest(index)==m['source_index_sha256'] and digest(source_path.read_bytes())==m['source_archive_sha256']
assert digest(base_index)==b['source_index_sha256']
def collect(root):
    return {p.relative_to(root).as_posix():p.read_bytes() for p in (root/'SP').rglob('*') if p.is_file()}
sources=collect(src); base_sources=collect(base_src)
assert index==checksum_index(sources) and base_index==checksum_index(base_sources)
assert not (base_sources.keys()-sources.keys())
changed={n for n,d in sources.items() if base_sources.get(n)!=d}
allowed={'SP/Makefile','SP/code/rend2/tr_local.h','SP/code/rend2/tr_init.c','SP/code/rend2/tr_glsl.c','SP/code/rend2/tr_shade.c','SP/code/rend2/tr_image.c','SP/code/rend2/tr_fbo.c','SP/code/rend2/tr_main.c','SP/code/rend2/tr_backend.c','SP/code/rend2/tr_dw_planar_math.inc','SP/code/rend2/tr_dw_water.inc','SP/code/rend2/tr_dw_water_policy.inc','SP/code/rend2/glsl/dwwater_vp.glsl','SP/code/rend2/glsl/dwwater_fp.glsl','SP/code/rend2/glsl/dwwaterlegacy_fp.glsl','SP/code/rend2/glsl/dwwaterlegacy_vp.glsl'}
assert changed==allowed==set(m['changed_source_paths'])
shaders={f'SP/code/rend2/glsl/{s}.glsl':digest(sources[f'SP/code/rend2/glsl/{s}.glsl']) for s in VOLUMETRIC_SHADERS}
assert shaders==b['embedded_shader_source_sha256']
water_shaders={n:digest(sources[n]) for n in sorted(allowed) if n.endswith('.glsl')}
assert all(x in runtime[module] for x in (b'r_dwWaterMode',b'r_dwWaterFlow',b'r_dwWaterPlanar',b'r_dwWaterColor_%s',b'r_dwWaterNorway',b'r_dwWaterDamNight',b'r_dwWaterOptics'))
approval=[
    'Владелец проверил Run 46873429408, подобрал индивидуальные цвета воды для разных карт и подтвердил, что механизм работает отлично.',
    'Владелец принял текущую реализацию V3B.1/V3B.2 с остаточным ограничением: более заметное течение Forest и Dam не восстановлено.',
    'Владелец прямо поручил прекратить дальнейшие тесты и доработки воды и создать Clean Production на базе Run 46628727827.'
]
report="""# DarkWolf Rend2 — Advanced Water V3B.2 Clean Production

Защищённая исходная база: Run 46628727827. Принятый игровой релиз: Run 46873429408.

## Приёмка владельцем
"""+'\n'.join('- '+x for x in approval)+"""

## Состав и ограничения
Включена принятая реализация V3B.2: отдельные Legacy/Planar GLSL, нормали, Fresnel/GGX, Cubemap, преломление прозрачной воды, планарные отражения, профиль Norway, ночной цвет Dam и индивидуальные RGB-профили 11 карт. Остаточное ограничение по выраженности движения воды принято владельцем. Планарные отражения ограничены одной плоскостью за кадр и основным списком видимых поверхностей; полноценное отражение неба не реализовано. Полная универсальность всех материалов и независимый сравнительный GPU-бенчмарк не подтверждены.

## Настройки
Конфигурации и значения по умолчанию сохранены побайтно из принятого теста. Планарные отражения включаются r_dwWaterPlanar 1, индивидуальный цвет — r_dwWaterColor_<map> "R G B" (0–255), default возвращает исходный цвет. Поддерживаемые карты: baseout, dam, dig, factory, forest, norway, sfm, swf, village1, village2, xlabs. Подобранные владельцем цвета не переданы для включения в ZIP. Перед обновлением сохранить пользовательский wolfconfig.cfg/autoexec.cfg и не перезаписывать их. Никакие пользовательские значения не навязываются.

## Promotion
Без перекомпиляции. Все 30 runtime-файлов и точный архив исходников побайтно совпадают с принятым тестом. По сравнению с защищённой базой изменён только renderer_sp_rend2_x64.dll. Защищённые шейдеры, другие runtime-файлы и прочие игровые ресурсы сохранены. Отдельная новая ветка и релиз; предыдущие версии не изменены. Направление модернизации воды закрыто по решению владельца.
"""
out=Path('dist');out.mkdir()
name='DarkWolf_Rend2_Advanced_Water_V3B_2_Clean_Production_Win64'
shutil.copyfile(source_path,out/source_path.name)
manifest={k:v for k,v in b.items() if k in ('accepted_optimizations','diagnostic_tools_included','diagnostic_code_retained_in_renderer','diagnostic_environment_cleared_by_launchers','launcher_mode','direct_exe_default_mode','fade_window')}
manifest.update({
 'status':'ADVANCED_WATER_V3B_2_CLEAN_PRODUCTION','promotion_run':int(os.environ['GITHUB_RUN_ID']),'promotion_commit':os.environ['GITHUB_SHA'],
 'tested_build_run':TEST,'tested_build_commit':TEST_SHA,'tested_zip_sha256':digest(test_path.read_bytes()),
 'previous_production_run':BASE,'previous_production_tag':'darkwolf-explosive-coverage-v1-1-clean-production-20261201',
 'accepted_test_tag':'dw-advanced-water-v3b2-color-test-46873429408','promoted_visual_fix':'Advanced Water V3B.2 Map Color',
 'approval':approval,'owner_acceptance':'Map Color mechanism accepted; explicit authorization to promote and close water development; residual motion limitation accepted',
 'performance':'NOT independently benchmarked; no full regression checklist claimed',
 'known_limitations':['Residual reduced flow visibility Forest/Dam','Single selected planar reflection plane, main visible-list coverage only, no sky reflection','Opaque water refraction unavailable','Full campaign material coverage not independently verified'],
 'runtime_recompiled':False,'runtime_files_byte_identical_to_accepted_v3b2':True,'runtime_files_sha256':hashes,
 'changed_runtime_files_vs_previous_production':[module],'changed_source_paths_vs_previous_production':sorted(changed),
 'binary_and_import_audit':m['binary_and_import_audit'],'embedded_shader_source_sha256':shaders,'water_shader_source_sha256':water_shaders,
 'source_index_sha256':digest(index),'exact_renderer_source_sha256':digest(source_path.read_bytes()),'exact_renderer_source_asset':source_path.name,'exact_source_archive_sha256':digest(source_path.read_bytes()),
 'user_color_values':'Not supplied; local archived settings remain user-managed','development_status':'CLOSED'})
remove={'SHA256SUMS.txt',manifest_name,'README_RU.md','CHANGELOG_RU.md'}
clean={n:d for n,d in test.items() if n not in remove}
clean['docs/WATER_V3B_2_ACCEPTED_TEST_MANIFEST.json']=test[manifest_name]
clean['README_RU.md']=report.encode()
clean['CHANGELOG_RU.md']=(report+'\n'+test['CHANGELOG_RU.md'].decode()).encode()
clean['PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md']=report.encode()
clean['PRODUCTION_MANIFEST.json']=(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n').encode()
clean['SHA256SUMS.txt']=checksum_index(clean)
write_zip(out/(name+'.zip'),clean,root=name)
final=unpack(out/(name+'.zip'))
assert final==clean
assert {n:d for n,d in final.items() if Path(n).suffix.lower() in RUNTIME_SUFFIXES}==runtime
assert all(final[n]==d for n,d in test.items() if n not in remove)
assert digest((out/source_path.name).read_bytes())==digest(source_path.read_bytes())
(out/'PRODUCTION_MANIFEST.json').write_bytes(clean['PRODUCTION_MANIFEST.json'])
(out/'PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md').write_bytes(report.encode())
(out/'SHA256SUMS.txt').write_bytes(checksum_index({p.name:p.read_bytes() for p in out.iterdir()}))
print('PASS: exact accepted V3B.2, 30 runtime files byte-identical to test; only renderer differs from protected production; exact source and protected shaders verified; no recompilation.')
