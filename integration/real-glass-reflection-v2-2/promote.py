"""Exact promotion of owner-accepted Real Glass Reflection V2.2; no rebuild."""
import copy,json,os,sys,shutil,re
from pathlib import Path
from tempfile import TemporaryDirectory
sys.path.insert(0,'integration/localvol-production')
from prepare import digest,unpack,checksum_index,inspect_configs,inspect_binaries,write_zip,RUNTIME_SUFFIXES
BASE=47258054177
BASE_SHA='388267d8644a5bb45ce107390218a6e28c6c9729'
TEST=47259773143
TEST_SHA='f3f36974768f0e9a35c2d03d5acf7c755b41e509'
name='DarkWolf_Rend2_Real_Glass_Reflection_V2_2_Clean_Production_Win64'
test_zip=Path('accepted/DarkWolf_Rend2_Real_Glass_Reflection_V2_2_Test_Win64.zip')
test_src=Path('accepted/DarkWolf_Rend2_Real_Glass_Reflection_V2_2_Exact_Source.tar.gz')
base_zip=Path('incoming/base.zip')
test=unpack(test_zip); base=unpack(base_zip)
for files in (test,base):
    assert files['SHA256SUMS.txt']==checksum_index({n:d for n,d in files.items() if n!='SHA256SUMS.txt'})
tm='REAL_GLASS_REFLECTION_TEST_MANIFEST.json'
assert test[tm]==Path('accepted',tm).read_bytes()
assert base['PRODUCTION_MANIFEST.json']==Path('incoming/PRODUCTION_MANIFEST.json').read_bytes()
m=json.loads(test[tm]); b=json.loads(base['PRODUCTION_MANIFEST.json'])
assert m['status']=='REAL_GLASS_REFLECTION_V2_2_TEST'
assert m['build_run']==TEST and m['build_commit']==TEST_SHA
assert m['base_run']==BASE and m['base_commit']==BASE_SHA
assert b['promotion_run']==BASE and b['promotion_commit']==BASE_SHA
assert test['docs/GLASS_V2_1_PROTECTED_PRODUCTION_MANIFEST.json']==base['PRODUCTION_MANIFEST.json']
assert m['base_zip_sha256']==digest(base_zip.read_bytes())
runtime={n:d for n,d in test.items() if Path(n).suffix.lower() in RUNTIME_SUFFIXES}
original={n:d for n,d in base.items() if Path(n).suffix.lower() in RUNTIME_SUFFIXES}
hashes={n:digest(d) for n,d in runtime.items()}
module='renderer_sp_rend2_x64.dll'
assert len(runtime)==len(original)==30 and runtime.keys()==original.keys()
assert hashes=={**m['unchanged_runtime_sha256'],module:m['renderer_sha256']}
assert b['runtime_files_sha256']=={n:digest(d) for n,d in original.items()}
assert {n for n,d in runtime.items() if d!=original[n]}=={module}==set(m['changed_runtime_files'])
for n,info in m['binary_and_import_audit'].items(): assert hashes[n]==info['sha256']
inspect_configs(runtime)
with TemporaryDirectory() as t:
    audit=inspect_binaries(Path(t),runtime,{'architecture_and_imports':m['binary_and_import_audit']})
base_meta={'SHA256SUMS.txt','PRODUCTION_MANIFEST.json','PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md','README_RU.md','CHANGELOG_RU.md'}
for n,d in base.items():
    if n not in base_meta and n!=module: assert test[n]==d,n
assert set(test)-set(base)<={tm,'docs/GLASS_V2_1_PROTECTED_PRODUCTION_MANIFEST.json'}
def collect(root):
    return {p.relative_to(root).as_posix():p.read_bytes() for p in (root/'SP').rglob('*') if p.is_file()}
src=Path('source'); base_src=Path('base-source')
sources=collect(src); previous=collect(base_src)
index=(src/'SOURCE_SHA256SUMS.txt').read_bytes()
base_index=(base_src/'SOURCE_SHA256SUMS.txt').read_bytes()
assert digest(index)==m['source_index_sha256']
assert digest(test_src.read_bytes())==m['source_archive_sha256']
assert digest(base_index)==b['source_index_sha256']
assert index==checksum_index(sources) and base_index==checksum_index(previous)
prefix='SP/code/rend2/'
allowed={prefix+n for n in ('tr_local.h','tr_init.c','tr_image.c','tr_fbo.c','tr_backend.c','tr_glsl.c','tr_shade.c','tr_world.c','tr_main.c','tr_dw_glass_view.inc','tr_dw_glass_draw.inc','tr_dw_glass_glsl.inc')}
added=set()
assert previous.keys()==sources.keys()
changed={n for n in previous if previous[n]!=sources[n]}
assert changed==allowed==set(m['changed_source_paths']),changed
assert sources[prefix+'tr_dw_glass_policy.inc']==previous[prefix+'tr_dw_glass_policy.inc']
for n,d in previous.items():
    if '/glsl/' in n or 'tr_dw_water' in n: assert sources[n]==d,n
for n,h in b['embedded_shader_source_sha256'].items(): assert digest(sources[n])==digest(previous[n])==h
for n,h in b['water_shader_source_sha256'].items(): assert digest(sources[n])==digest(previous[n])==h
for marker in (b'r_dwGlassReflection',b'r_dwGlassQuality',b'r_dwGlassEntityVisibility',b'r_dwGlassStable',b'DW Glass V2.2',b'r_dwWaterReflectStable',b'r_dwMsaaEdgeFix',b'r_flareGpuVisibility'):
    assert marker in runtime[module],marker
init=sources[prefix+'tr_init.c'].decode()
for var in ('r_dwGlassReflection','r_dwGlassStrength','r_dwGlassEntityVisibility','r_dwGlassStable','r_dwGlassQuality'):
    assert re.search(r'Cvar_Get\s*\(\s*"'+var+r'"\s*,\s*"1"',init),var
assert re.search(r'Cvar_Get\s*\(\s*"r_dwGlassPlanes"\s*,\s*"2"',init)
assert b['msaa_edge_fix_default']==1
approval=[
 'Владелец подтвердил одновременное отражение окружающего мира и игрока в стёклах углового шкафа Trainyard в Run 47259773143.',
 'Владелец проверил cg_thirdPerson 1: особенности позы при приседании и движении назад воспроизводятся вне отражения. Замечание не специфично для отражения; игровая анимация не изменяется в этом релизе.',
 '4 декабря 2026 г. владелец явно принял V2.2 и поручил создать Clean Production.'
]
report="""# DarkWolf Rend2 — Real Glass Reflection V2.2 Clean Production

Защищённая исходная база: Run 47258054177. Принятый тест: Run 47259773143.

## Приёмка владельцем
"""+'\n'.join('- '+a for a in approval)+"""

## Реализация и настройки
Universal Multi-Plane Stable Reflections: до четырёх независимых отражательных плоскостей, по умолчанию две. Отдельные итоговые буферы, общий временный MSAA-буфер, независимые списки моделей, стабилизация выбора и исключительное смешивание по ближайшей плоскости. Сохранены режимы качества V2.1: r_dwGlassQuality 1 (75% по каждой оси и MSAA 2x при доступности), 2 (полное разрешение и MSAA 2x), 3 (полное разрешение без MSAA), 0 (половинное разрешение без MSAA). r_dwGlassPlanes 1–4, по умолчанию 2, переключается без vid_restart. Качество меняется с vid_restart. r_dwGlassReflection 1, r_dwGlassEntityVisibility 1, r_dwGlassStable 1, r_dwGlassStrength 1. Неограниченное количество плоскостей, изогнутые стёкла и модели, не переданные игровой логикой, не поддерживаются. При превышении лимита плоскости конкурируют за слоты.

## Exact Promotion
Все 30 runtime-файлов и точный архив исходников побайтно совпадают с принятым тестом. По сравнению с защищённой базой изменён только renderer_sp_rend2_x64.dll; 12 исходных файлов рендерера изменены, новых файлов SP нет. Защищённые GLSL-шейдеры, код воды, политика стеклянных материалов и игровая логика сохранены. Повторная компиляция, изменения графического алгоритма или пользовательских конфигураций отсутствуют. Предыдущие релизы сохранены для отката. На скриншоте пользователя 93 FPS; независимый сравнительный FPS/frametime-бенчмарк и полный регрессионный тест всех карт не проводились. Дополнительные отражательные проходы могут повышать нагрузку.
"""
out=Path('dist');out.mkdir()
shutil.copyfile(test_src,out/test_src.name)
manifest=copy.deepcopy(b)
for k in list(manifest):
    if k.startswith('runtime_files_byte_identical_to_accepted_'): manifest.pop(k)
manifest.update({
 'status':'REAL_GLASS_REFLECTION_V2_2_CLEAN_PRODUCTION',
 'promotion_run':int(os.environ['GITHUB_RUN_ID']),'promotion_commit':os.environ['GITHUB_SHA'],
 'previous_production_run':BASE,'previous_production_tag':'darkwolf-real-glass-reflection-v2-1-clean-production-20261204',
 'tested_build_run':TEST,'tested_build_commit':TEST_SHA,'tested_zip_sha256':digest(test_zip.read_bytes()),
 'accepted_test_tag':'dw-real-glass-reflection-v2-2-test-47259773143',
 'promoted_visual_fix':'Real Glass Reflection V2.2',
 'approval':approval,'owner_acceptance':'Owner confirmed simultaneous glass reflections and reproduced animation behavior outside reflection, explicitly authorized Clean Production on 2026-12-04',
 'performance':'No independent comparative FPS/frametime benchmark supplied; no quantitative no-regression claim',
 'runtime_recompiled':False,'runtime_files_byte_identical_to_accepted_test':True,
 'runtime_files_sha256':hashes,'changed_runtime_files_vs_previous_production':[module],
 'changed_source_paths_vs_previous_production':sorted(changed|added),'changed_source_paths_vs_accepted_test':[],
 'binary_and_import_audit':audit,'source_index_sha256':digest(index),
 'exact_renderer_source_sha256':digest(test_src.read_bytes()),'exact_renderer_source_asset':test_src.name,
 'exact_source_archive_sha256':digest(test_src.read_bytes()),
 'glass_reflection_default':1,'glass_entity_visibility_default':1,'glass_stable_default':1,
 'glass_strength_default':1,'glass_quality_default':1,'glass_quality_range':[0,3],'glass_planes_default':2,'glass_planes_range':[1,4],
 'development_status':'FINALIZED_OWNER_ACCEPTED'})
remove={'SHA256SUMS.txt',tm,'README_RU.md','CHANGELOG_RU.md'}
clean={n:d for n,d in test.items() if n not in remove}
clean['docs/GLASS_V2_2_ACCEPTED_TEST_MANIFEST.json']=test[tm]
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
assert digest((out/test_src.name).read_bytes())==digest(test_src.read_bytes())
(out/'PRODUCTION_MANIFEST.json').write_bytes(clean['PRODUCTION_MANIFEST.json'])
(out/'PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md').write_bytes(report.encode())
(out/'SHA256SUMS.txt').write_bytes(checksum_index({p.name:p.read_bytes() for p in out.iterdir()}))
print('PASS Exact Promotion: all 30 runtime files and exact source archive identical to accepted V2.2; only Rend2 DLL changed vs protected production; 12 modified source paths, no added SP files; protected GLSL and water unchanged; no recompilation.')
