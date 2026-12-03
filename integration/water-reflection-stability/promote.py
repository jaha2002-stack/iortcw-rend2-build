"""Exact owner-accepted reflection stability promotion. No runtime rebuild."""
import copy,json,os,sys,shutil
from pathlib import Path
sys.path.insert(0,'integration/localvol-production')
from prepare import digest,unpack,checksum_index,inspect_configs,write_zip,RUNTIME_SUFFIXES
BASE=47048141368
BASE_SHA='d77343fe1f6a9b1d761fe19e76c2cc524bf132db'
TEST=47052416276
TEST_SHA='91c7479e86ffa94100fe6914b9326beeb6c601f9'
test_zip=Path('accepted/DarkWolf_Rend2_Water_Reflection_Stability_V1_Test_Win64.zip')
test_src=Path('accepted/DarkWolf_Rend2_Water_Reflection_Stability_V1_Exact_Source.tar.gz')
base_zip=Path('incoming/base.zip')
test=unpack(test_zip); base=unpack(base_zip)
for files in (test,base):
    assert files['SHA256SUMS.txt']==checksum_index({n:d for n,d in files.items() if n!='SHA256SUMS.txt'})
test_manifest='WATER_REFLECTION_STABILITY_TEST_MANIFEST.json'
assert test[test_manifest]==Path('accepted',test_manifest).read_bytes()
assert base['PRODUCTION_MANIFEST.json']==Path('incoming/PRODUCTION_MANIFEST.json').read_bytes()
m=json.loads(test[test_manifest]); b=json.loads(base['PRODUCTION_MANIFEST.json'])
assert m['status']=='WATER_REFLECTION_STABILITY_V1_TEST'
assert m['build_run']==TEST and m['build_commit']==TEST_SHA
assert m['base_run']==BASE and m['base_commit']==BASE_SHA
assert b['promotion_run']==BASE and b['promotion_commit']==BASE_SHA
assert m['base_zip_sha256']==digest(base_zip.read_bytes())
assert test['docs/REFLECTION_BASE_PRODUCTION_MANIFEST.json']==base['PRODUCTION_MANIFEST.json']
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
assert set(test)-set(base)<={test_manifest,'docs/REFLECTION_BASE_PRODUCTION_MANIFEST.json'}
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
assert previous.keys()==sources.keys()
changed={n for n,d in sources.items() if previous[n]!=d}
allowed={'SP/code/rend2/'+n for n in ('tr_main.c','tr_world.c','tr_local.h','tr_init.c','tr_dw_water.inc','glsl/dwwater_fp.glsl')}
assert changed==allowed==set(m['changed_source_paths'])
for n,h in b['embedded_shader_source_sha256'].items():
    assert digest(sources[n])==digest(previous[n])==h
water={}
for n,h in b['water_shader_source_sha256'].items():
    assert digest(previous[n])==h
    water[n]=digest(sources[n])
    if n not in changed: assert water[n]==h
for n in ('tr_glsl.c','glsl/lightall_vp.glsl','glsl/lightall_fp.glsl','glsl/generic_vp.glsl','glsl/generic_fp.glsl'):
    k='SP/code/rend2/'+n
    assert sources[k]==previous[k]
for marker in (b'r_dwWaterReflectStable',b'DW Water Reflection Stability V1',b'r_dwMsaaEdgeFix',b'DW_MSAA_EDGE_V2',b'r_dwWaterColor_%s',b'r_flareGpuVisibility'):
    assert marker in runtime[module]
assert b['msaa_edge_fix_default']==1
approval=[
    'При r_dwWaterReflectStable 1 движения камеры вверх и вниз больше не вызывают исчезновения отражений.',
    'Все остальные достигнутые эффекты и качество отражений сохранены. Других дефектов не обнаружено.',
    'Владелец поручил создать Clean Production Release на базе Run 47048141368.'
]
report="""# DarkWolf Rend2 — Water Reflection Stability V1 Clean Production

Защищённая база: Run 47048141368 (Universal MSAA Edge V2 Clean Production). Принятый тест: Run 47052416276.

## Приёмка владельцем
"""+'\n'.join('- '+a for a in approval)+"""

## Реализация
Независимый от основного ракурса отбор BSP-геометрии и представленных brush-моделей для отражений, стабилизация выбора водной плоскости и дальней границы зеркальной камеры, возврат к неискажённой выборке при попадании в пустой участок глубины. r_dwWaterReflectStable 1 — исправленный режим по умолчанию; 0 — прежний режим для сравнения. Сохранены Universal MSAA Edge V2, индивидуальные цвета воды V3B.2, преломление и ранее принятые эффекты. Не добавлены новые FBO или проходы рендеринга. Ограничение одной плоскости отражений, неполное отражение неба и моделей вне основного списка остаются. Независимый количественный FPS/frametime-бенчмарк не проводился; отдельные результаты по каждой карте не заявлены.

## Exact Promotion
Все 30 runtime-файлов и точный архив исходного кода побайтно совпадают с принятым тестом. По сравнению с защищённой базой изменён только renderer_sp_rend2_x64.dll; шесть файлов исходников изменены в рамках исправления отражений. LightAll, Generic, tr_glsl.c и защищённые шейдеры сохранены. Повторная компиляция и дополнительные графические изменения отсутствуют. Локальные пользовательские цвета и настройки не включаются принудительно; при установке сохраните wolfconfig.cfg и autoexec.cfg. Предыдущие релизы сохранены для отката.
"""
out=Path('dist');out.mkdir()
name='DarkWolf_Rend2_Water_Reflection_Stability_V1_Clean_Production_Win64'
shutil.copyfile(test_src,out/test_src.name)
manifest=copy.deepcopy(b)
for stale in ('runtime_files_byte_identical_to_accepted_v3b2',):
    manifest.pop(stale,None)
manifest.update({
 'status':'WATER_REFLECTION_STABILITY_V1_CLEAN_PRODUCTION',
 'promotion_run':int(os.environ['GITHUB_RUN_ID']),'promotion_commit':os.environ['GITHUB_SHA'],
 'previous_production_run':BASE,'previous_production_tag':'darkwolf-universal-msaa-edge-v2-clean-production-20261203',
 'tested_build_run':TEST,'tested_build_commit':TEST_SHA,'tested_zip_sha256':digest(test_zip.read_bytes()),
 'accepted_test_tag':'dw-water-reflection-stability-v1-test-47052416276',
 'promoted_visual_fix':'Water Reflection Stability V1',
 'approval':approval,'owner_acceptance':'Owner confirmed angle-dependent reflection loss eliminated, other achieved effects and reflection quality retained, no other defects found; explicitly authorized promotion',
 'performance':'Independent comparative FPS/frametime benchmark not supplied; no quantitative no-regression claim',
 'runtime_recompiled':False,'runtime_files_byte_identical_to_accepted_test':True,
 'runtime_files_sha256':hashes,'changed_runtime_files_vs_previous_production':[module],
 'changed_source_paths_vs_previous_production':sorted(changed),'changed_source_paths_vs_accepted_test':[],
 'binary_and_import_audit':m['binary_and_import_audit'],'water_shader_source_sha256':water,
 'source_index_sha256':digest(index),'exact_renderer_source_sha256':digest(test_src.read_bytes()),
 'exact_renderer_source_asset':test_src.name,'exact_source_archive_sha256':digest(test_src.read_bytes()),
 'water_reflect_stable_default':1,'water_reflect_stable_range':[0,1],
 'development_status':'FINALIZED_OWNER_ACCEPTED'})
remove={'SHA256SUMS.txt',test_manifest,'README_RU.md','CHANGELOG_RU.md'}
clean={n:d for n,d in test.items() if n not in remove}
clean['docs/REFLECTION_V1_ACCEPTED_TEST_MANIFEST.json']=test[test_manifest]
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
print('PASS Exact Promotion: 30 runtime files identical to accepted test, only Rend2 DLL changed vs protected base; six source files allowed; MSAA Edge V2 and protected shaders unchanged; no recompilation.')
