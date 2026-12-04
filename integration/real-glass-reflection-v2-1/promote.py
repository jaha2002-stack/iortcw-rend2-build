"""Exact promotion of owner-accepted Real Glass Reflection V2.1; no rebuild."""
import copy,json,os,sys,shutil,re
from pathlib import Path
from tempfile import TemporaryDirectory
sys.path.insert(0,'integration/localvol-production')
from prepare import digest,unpack,checksum_index,inspect_configs,inspect_binaries,write_zip,RUNTIME_SUFFIXES
BASE=47056528150
BASE_SHA='314efbba5e46b4d09e20278af8d176676bd30667'
TEST=47115183976
TEST_SHA='498f14c3ed3a3a99aed2436fb0cb73521689ba4e'
PARENT=47112893322
PARENT_SHA='f01ea5554678c9be9df343795934d97c67bdf369'
name='DarkWolf_Rend2_Real_Glass_Reflection_V2_1_Clean_Production_Win64'
test_zip=Path('accepted/DarkWolf_Rend2_Real_Glass_Reflection_V2_1_Test_Win64.zip')
test_src=Path('accepted/DarkWolf_Rend2_Real_Glass_Reflection_V2_1_Exact_Source.tar.gz')
base_zip=Path('incoming/base.zip')
test=unpack(test_zip); base=unpack(base_zip)
for files in (test,base):
    assert files['SHA256SUMS.txt']==checksum_index({n:d for n,d in files.items() if n!='SHA256SUMS.txt'})
tm='REAL_GLASS_REFLECTION_TEST_MANIFEST.json'
assert test[tm]==Path('accepted',tm).read_bytes()
assert base['PRODUCTION_MANIFEST.json']==Path('incoming/PRODUCTION_MANIFEST.json').read_bytes()
m=json.loads(test[tm]); b=json.loads(base['PRODUCTION_MANIFEST.json'])
assert m['status']=='REAL_GLASS_REFLECTION_V2_1_TEST'
assert m['build_run']==TEST and m['build_commit']==TEST_SHA
assert m['base_run']==BASE and m['base_commit']==BASE_SHA
assert m['parent_test_run']==PARENT and m['parent_test_commit']==PARENT_SHA
assert b['promotion_run']==BASE and b['promotion_commit']==BASE_SHA
assert test['docs/PROTECTED_BASE_PRODUCTION_MANIFEST.json']==base['PRODUCTION_MANIFEST.json']
v2=json.loads(test['docs/GLASS_V2_TEST_MANIFEST.json'])
v1=json.loads(test['docs/GLASS_V1_TEST_MANIFEST.json'])
assert v2['build_run']==PARENT and v2['build_commit']==PARENT_SHA
assert v2['parent_test_run']==47107483524 and v1['build_run']==47107483524
assert v2['parent_test_commit']==v1['build_commit']
assert v1['base_zip_sha256']==digest(base_zip.read_bytes())
assert v2['base_zip_sha256']=='0ee2f9ec8e462d1cba392788ca2e99ed35029b9f9e13c5f8f3b0dafe28d30083'
assert m['base_zip_sha256']=='07b5f26b0aa443171e36dbfac7f708a3849d3c67e1e2b2d286505ccc98800834'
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
assert set(test)-set(base)<={tm,'docs/PROTECTED_BASE_PRODUCTION_MANIFEST.json','docs/GLASS_V1_TEST_MANIFEST.json','docs/GLASS_V2_TEST_MANIFEST.json'}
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
allowed={prefix+n for n in ('tr_main.c','tr_world.c','tr_local.h','tr_init.c','tr_image.c','tr_fbo.c','tr_glsl.c','tr_backend.c','tr_shade.c')}
added={prefix+'tr_dw_glass_'+n+'.inc' for n in ('policy','glsl','view','draw')}
assert previous.keys()<=sources.keys()
assert sources.keys()-previous.keys()==added
changed={n for n in previous if previous[n]!=sources[n]}
assert changed==allowed,changed
assert changed|added==set(v1['changed_source_paths'])|set(v2['changed_source_paths'])|set(m['changed_source_paths'])
for n,d in previous.items():
    if '/glsl/' in n or 'tr_dw_water' in n: assert sources[n]==d,n
for n,h in b['embedded_shader_source_sha256'].items(): assert digest(sources[n])==digest(previous[n])==h
for n,h in b['water_shader_source_sha256'].items(): assert digest(sources[n])==digest(previous[n])==h
for marker in (b'r_dwGlassReflection',b'r_dwGlassQuality',b'r_dwGlassEntityVisibility',b'r_dwGlassStable',b'DW Glass V2.1',b'r_dwWaterReflectStable',b'r_dwMsaaEdgeFix',b'r_flareGpuVisibility'):
    assert marker in runtime[module],marker
init=sources[prefix+'tr_init.c'].decode()
for var in ('r_dwGlassReflection','r_dwGlassStrength','r_dwGlassEntityVisibility','r_dwGlassStable','r_dwGlassQuality'):
    assert re.search(r'Cvar_Get\s*\(\s*"'+var+r'"\s*,\s*"1"',init),var
assert b['msaa_edge_fix_default']==1
approval=[
 'Владелец подтвердил, что V2 отражает игрока, аптечки и предметы.',
 'Владелец подтвердил существенное улучшение качества V2.1, предоставил снимки режимов r_dwGlassQuality 1, 2 и 3 и прямо поручил создать Clean Production Release 4 декабря 2026 г.'
]
report="""# DarkWolf Rend2 — Real Glass Reflection V2.1 Clean Production

Защищённая исходная база: Run 47056528150. Принятый тест: Run 47115183976. Промежуточные тесты: V1 47107483524, V2 47112893322.

## Приёмка владельцем
"""+'\n'.join('- '+a for a in approval)+"""

## Реализация и настройки
Реальное плоское отражение стекла с независимым отбором BSP и переданных рендереру моделей, стабилизацией выбора плоскости, Fresnel и отдельным FBO. Сохранены оригинальная прозрачность и материалы в соответствии с реализацией принятого теста. r_dwGlassReflection 1, r_dwGlassEntityVisibility 1, r_dwGlassStable 1, r_dwGlassStrength 1, r_dwGlassQuality 1 — неизменённые исходные значения по умолчанию. Quality 0: половинное разрешение без MSAA; 1: 75% по каждой оси и 2x MSAA; 2: полное разрешение и 2x MSAA; 3: полное разрешение без MSAA. Смена качества требует vid_restart. При недоступности дополнительного MSAA FBO применяется односэмпловый режим. Один отражательный проход, одна выбранная плоскость за кадр; изогнутые стёкла, одновременные непараллельные плоскости и модели, не переданные игровой логикой в рендерер, остаются ограничениями.

## Exact Promotion
Все 30 runtime-файлов и точный архив исходников побайтно совпадают с принятым тестом. По сравнению с защищённой базой изменён только renderer_sp_rend2_x64.dll; девять исходных файлов рендерера изменены, четыре стеклянных include добавлены. Исходники защищённых GLSL-шейдеров и воды сохранены. Повторная компиляция, изменения графического алгоритма, настроек и пользовательских конфигураций отсутствуют. Предыдущие релизы сохранены для отката. Используйте собственные игровые PK3 и сохраните пользовательские wolfconfig.cfg, autoexec.cfg. Не проводился независимый количественный сравнительный FPS/frametime-бенчмарк или полный визуальный регрессионный тест всех карт. Три предоставленных снимка показывают 83, 88 и 76 FPS соответственно; это не сравнительный бенчмарк.
"""
out=Path('dist');out.mkdir()
shutil.copyfile(test_src,out/test_src.name)
manifest=copy.deepcopy(b)
for k in list(manifest):
    if k.startswith('runtime_files_byte_identical_to_accepted_'): manifest.pop(k)
manifest.update({
 'status':'REAL_GLASS_REFLECTION_V2_1_CLEAN_PRODUCTION',
 'promotion_run':int(os.environ['GITHUB_RUN_ID']),'promotion_commit':os.environ['GITHUB_SHA'],
 'previous_production_run':BASE,'previous_production_tag':'darkwolf-water-reflection-stability-v1-clean-production-20261203',
 'tested_build_run':TEST,'tested_build_commit':TEST_SHA,'tested_zip_sha256':digest(test_zip.read_bytes()),
 'accepted_test_tag':'dw-real-glass-reflection-v2-1-test-47115183976',
 'promoted_visual_fix':'Real Glass Reflection V2.1',
 'approval':approval,'owner_acceptance':'Owner confirmed improved reflection quality and authorized Clean Production on 2026-12-04',
 'performance':'No independent comparative FPS/frametime benchmark supplied; no quantitative no-regression claim',
 'runtime_recompiled':False,'runtime_files_byte_identical_to_accepted_test':True,
 'runtime_files_sha256':hashes,'changed_runtime_files_vs_previous_production':[module],
 'changed_source_paths_vs_previous_production':sorted(changed|added),'changed_source_paths_vs_accepted_test':[],
 'binary_and_import_audit':audit,'source_index_sha256':digest(index),
 'exact_renderer_source_sha256':digest(test_src.read_bytes()),'exact_renderer_source_asset':test_src.name,
 'exact_source_archive_sha256':digest(test_src.read_bytes()),
 'glass_reflection_default':1,'glass_entity_visibility_default':1,'glass_stable_default':1,
 'glass_strength_default':1,'glass_quality_default':1,'glass_quality_range':[0,3],
 'development_status':'FINALIZED_OWNER_ACCEPTED'})
remove={'SHA256SUMS.txt',tm,'README_RU.md','CHANGELOG_RU.md'}
clean={n:d for n,d in test.items() if n not in remove}
clean['docs/GLASS_V2_1_ACCEPTED_TEST_MANIFEST.json']=test[tm]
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
print('PASS Exact Promotion: all 30 runtime files and exact source archive identical to accepted V2.1; only Rend2 DLL changed vs protected production; nine modified and four added source paths; protected GLSL and water unchanged; no recompilation.')
