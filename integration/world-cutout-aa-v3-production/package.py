import os,json,sys,hashlib,copy,re
from pathlib import Path
from tempfile import TemporaryDirectory
sys.path.insert(0,'integration/localvol-production')
from prepare import digest,unpack,checksum_index,inspect_configs,inspect_binaries,write_zip,write_source_archive,RUNTIME_SUFFIXES
src=Path('source')
base=unpack(Path('incoming/base.zip'))
assert base['SHA256SUMS.txt']==checksum_index({n:d for n,d in base.items() if n!='SHA256SUMS.txt'})
m=json.loads(base['PRODUCTION_MANIFEST.json'])
assert m['status']=='ALPHA_CUTOUT_EDGE_FIX_V1_1_CLEAN_PRODUCTION'
assert m['promotion_run']==47294708822 and m['promotion_commit']=='a55580eb2f88608e152e2d6fd905467ac893f00b'
idx=(src/'SOURCE_SHA256SUMS.txt').read_bytes()
assert digest(idx)==m['source_index_sha256']
prior={n:h for h,n in (l.split('  ',1) for l in idx.decode().splitlines())}
sources={p.relative_to(src).as_posix():p.read_bytes() for p in (src/'SP').rglob('*') if p.is_file() and 'build' not in p.relative_to(src/'SP').parts}
prefix='SP/code/rend2/'
allowed={prefix+n for n in ('tr_init.c','tr_local.h','tr_shade.c','glsl/lightall_fp.glsl','glsl/generic_fp.glsl')}
added=set()
assert prior.keys()<=sources.keys()
assert sources.keys()-prior.keys()==added
changed={n for n in prior if digest(sources[n])!=prior[n]}
assert changed==allowed,changed
# Preserve original dynamic-light pass exactly: no V1 mode 2 code.
shade=sources[prefix+'tr_shade.c']
assert b'DW_FoliageForwardAlpha' not in shade and b'DW_FoliageCutout' not in shade
assert b'r_dwAlphaCutoutEdgeFix' in shade and b'r_dwWorldCutoutAA' in shade
assert all(digest(sources[n])==h for n,h in prior.items() if n not in allowed and ('/glsl/' in n or 'tr_dw_water' in n or n.endswith('/tr_dw_glass_policy.inc')))
runtime={n:d for n,d in base.items() if Path(n).suffix.lower() in RUNTIME_SUFFIXES}
assert {n:digest(d) for n,d in runtime.items()}==m['runtime_files_sha256']
module='renderer_sp_rend2_x64.dll'
candidates=list((src/'SP/build/release-mingw32-x86_64').rglob(module))
assert len(candidates)==1,candidates
runtime[module]=candidates[0].read_bytes()
assert {n for n,d in runtime.items() if d!=base[n]}=={module}
assert all(s in runtime[module] for s in (b'r_dwGlassReflection',b'r_dwGlassStrength',b'DW Glass V2.2',b'r_dwAlphaCutoutEdgeFix',b'r_dwWorldCutoutAA',b'r_dwGlassPlanes',b'r_dwGlassQuality',b'r_dwGlassEntityVisibility',b'r_dwGlassStable',b'r_dwWaterReflectStable',b'r_dwMsaaEdgeFix',b'r_flareGpuVisibility'))
assert len(runtime)==30
assert b'r_dwCutoutPipeline' not in runtime[module]
assert b'DW_WORLD_CUTOUT_AA_V3 SOURCE_BOX_ESTIMATE' not in runtime[module]
assert b'DW_WORLD_CUTOUT_AA_V3 DRAW' not in runtime[module]
assert re.search(rb'Cvar_Get\s*\(\s*"r_dwWorldCutoutAA"\s*,\s*"2"',sources[prefix+'tr_init.c'])
assert re.search(rb'Cvar_Get\s*\(\s*"r_dwAlphaCutoutEdgeFix"\s*,\s*"1"',sources[prefix+'tr_init.c'])
inspect_configs(runtime)
expected=copy.deepcopy(m['binary_and_import_audit']);expected[module]['sha256']=digest(runtime[module])
with TemporaryDirectory() as tmp:
    audit=inspect_binaries(Path(tmp),runtime,{'architecture_and_imports':expected})
out=Path('dist');out.mkdir()
name='DarkWolf_Rend2_World_Cutout_AA_V3_Clean_Production_Win64'
source_name='DarkWolf_Rend2_World_Cutout_AA_V3_Exact_Source'
new_idx=checksum_index(sources)
extras={p.relative_to(src).as_posix():p.read_bytes() for p in (src/'integration').rglob('*') if p.is_file()}
for p in Path('integration/world-cutout-aa-v3-production').glob('*'):
    if p.is_file(): extras['integration/world-cutout-aa-v3-production/'+p.name]=p.read_bytes()
source_file=out/(source_name+'.tar.gz')
write_source_archive(source_file,{**sources,**extras,'SOURCE_SHA256SUMS.txt':new_idx},root=source_name)
test_zip=Path('accepted/DarkWolf_Rend2_World_Cutout_AA_V3_Test_Win64.zip')
test_src=Path('accepted/DarkWolf_Rend2_World_Cutout_AA_V3_Exact_Source.tar.gz')
test=unpack(test_zip)
tm='WORLD_CUTOUT_AA_TEST_MANIFEST.json'
assert test['SHA256SUMS.txt']==checksum_index({n:d for n,d in test.items() if n!='SHA256SUMS.txt'})
assert test[tm]==Path('accepted',tm).read_bytes()
t=json.loads(test[tm])
assert t['status']=='WORLD_CUTOUT_AA_V3_TEST'
assert t['build_run']==47309838961 and t['build_commit']=='3a85603aa1cfef8e7cc43bb5f997753b7ef97a1a'
assert t['base_run']==47294708822 and t['base_commit']==m['promotion_commit']
assert t['base_zip_sha256']==digest(Path('incoming/base.zip').read_bytes())
assert t['source_archive_sha256']==digest(test_src.read_bytes())
assert t['renderer_sha256']==digest(test[module])
assert {n:digest(test[n]) for n in runtime if n!=module}==t['unchanged_runtime_sha256']
accepted=Path('accepted-source')
accepted_files={p.relative_to(accepted).as_posix():p.read_bytes() for p in (accepted/'SP').rglob('*') if p.is_file()}
assert checksum_index(accepted_files)==(accepted/'SOURCE_SHA256SUMS.txt').read_bytes()
assert digest((accepted/'SOURCE_SHA256SUMS.txt').read_bytes())==t['source_index_sha256']
assert set(sources)==set(accepted_files)
delta={n for n in sources if sources[n]!=accepted_files[n]}
assert delta=={prefix+n for n in ('tr_init.c','tr_local.h','tr_shade.c','tr_fbo.c','tr_fbo.h','tr_texture_ai_b2_v24.inc')},delta
approval=[
 'Владелец подтвердил, что первоначальные крупные лесенки на трубчатых поручнях XLabs исчезли.',
 'Различия между диагностическими режимами 1, 2 и 3 не замечены; новых дефектов не обнаружено.',
 'Владелец проверил Chateau: растительность и люстры без регрессий.',
 'Владелец разрешил завершить эксперименты, выбрать оптимальный алгоритм и создать Clean Production.'
]
report="""# DarkWolf Rend2 — Universal World Alpha Cutout AA V3 Clean Production

Защищённая база Run 47294708822; принятый диагностический тест Run 47309838961.

## Приёмка владельцем
"""+'\n'.join('- '+a for a in approval)+"""

## Production
Adaptive A2C для подходящих WORLD/BRUSH GE128 материалов, включая AGEN_VERTEX, с согласованным допуском в depth/color. r_dwWorldCutoutAA 2 по умолчанию; 0 — прежнее поведение, 1 — обычный A2C. Диагностические отключения глубины и освещения, трассировка, CPU-анализ mipmap и экспериментальный sample shading удалены. Исходные FBO, texture picker и алгоритм моделей V1.1 сохранены. GLSL-исходники двух изменённых шейдеров идентичны принятому V3. Новые проходы, текстуры, PK3 и игровая логика отсутствуют. Настройки пользователя не перезаписываются; сохранённое значение может переопределить default (для восстановления /reset r_dwWorldCutoutAA). Для работы нужен штатный MSAA и r_dwA2C 1.

## Метод финализации
Controlled clean rebuild, не побайтовый Exact Promotion: новая DLL с принятым алгоритмом, новым default и исключённой диагностикой. Остальные 29 runtime-файлов совпадают с защищённой базой и принятым тестом. Остаточный aliasing принят владельцем. Независимый количественный FPS/frametime-бенчмарк отсутствует; итоговая очищенная DLL не проходила самостоятельную игровую проверку. Предыдущая база и принятый тест сохранены для отката.
"""
manifest=copy.deepcopy(m)
for k in list(manifest):
    if k.startswith('runtime_files_byte_identical_to_accepted_'): manifest.pop(k)
manifest.update({
 'status':'WORLD_CUTOUT_AA_V3_CLEAN_PRODUCTION',
 'promotion_run':int(os.environ['GITHUB_RUN_ID']),'promotion_commit':os.environ['GITHUB_SHA'],
 'previous_production_run':47294708822,'previous_production_tag':'darkwolf-alpha-cutout-edge-v1-1-clean-production-20261204',
 'tested_build_run':47309838961,'tested_build_commit':t['build_commit'],'tested_zip_sha256':digest(test_zip.read_bytes()),
 'accepted_test_tag':'dw-world-cutout-aa-v3-test-47309838961',
 'promoted_visual_fix':'Universal World Alpha Cutout AA V3 Adaptive A2C',
 'approval':approval,'owner_acceptance':'Owner accepted substantial railing edge improvement and authorized selection of optimal mode and clean release; Chateau checked',
 'performance':'No independent comparative benchmark supplied; no quantitative no-regression claim',
 'runtime_recompiled':True,'runtime_files_byte_identical_to_accepted_test':False,
 'runtime_files_sha256':{n:digest(d) for n,d in runtime.items()},'changed_runtime_files_vs_previous_production':[module],
 'changed_source_paths_vs_previous_production':sorted(changed),'changed_source_paths_vs_accepted_test':sorted(delta),
 'binary_and_import_audit':audit,'source_index_sha256':digest(new_idx),
 'exact_renderer_source_sha256':digest(source_file.read_bytes()),'exact_renderer_source_asset':source_file.name,
 'exact_source_archive_sha256':digest(source_file.read_bytes()),
 'world_cutout_aa_default':2,'world_cutout_aa_range':[0,2],
 'development_status':'FINALIZED_OWNER_ACCEPTED_ALGORITHM_CLEAN_REBUILD',
 'final_binary_visual_acceptance':'Not independently game tested; owner accepted V3 algorithm and requested clean rebuild'})
for field in ('embedded_shader_source_sha256','water_shader_source_sha256'):
    if field in manifest:
        for n in manifest[field]:
            if n in sources:
                manifest[field][n]=digest(sources[n])
clean={n:d for n,d in base.items() if n not in {'SHA256SUMS.txt','PRODUCTION_MANIFEST.json','PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md','README_RU.md','CHANGELOG_RU.md'}}
clean.update(runtime)
clean['docs/ALPHA_CUTOUT_V1_1_PROTECTED_PRODUCTION_MANIFEST.json']=base['PRODUCTION_MANIFEST.json']
clean['docs/WORLD_CUTOUT_AA_V3_ACCEPTED_TEST_MANIFEST.json']=test[tm]
clean['README_RU.md']=report.encode()
clean['CHANGELOG_RU.md']=(report+'\n'+base['CHANGELOG_RU.md'].decode()).encode()
clean['PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md']=report.encode()
clean['PRODUCTION_MANIFEST.json']=(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n').encode()
clean['SHA256SUMS.txt']=checksum_index(clean)
write_zip(out/(name+'.zip'),clean,root=name)
assert unpack(out/(name+'.zip'))==clean
(out/'PRODUCTION_MANIFEST.json').write_bytes(clean['PRODUCTION_MANIFEST.json'])
(out/'PRODUCTION_RELEASE_FINALIZATION_REPORT_RU.md').write_bytes(report.encode())
(out/'SHA256SUMS.txt').write_bytes(checksum_index({p.name:p.read_bytes() for p in out.iterdir()}))
print('PASS Controlled Clean Rebuild: 29 runtime files unchanged, accepted GLSL byte identical, diagnostic paths removed, default 2.')
