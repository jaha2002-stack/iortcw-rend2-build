from hashlib import sha256
from zipfile import ZipFile

PATH = 'Main/zzzzzzz_dw_muzzle_flash_v2.pk3'
PIN = {PATH: '9469370921e894cdc9241bd29e1febd38a983256a15d08b336213bba2ccef147'}


def verified(files, prior):
    # Forest tracks assets outside its 32-file runtime index.
    pk = {n:b for n,b in files.items() if n.lower().endswith('.pk3')}
    if prior.get('accepted_test_pk3_sha256') != PIN or prior.get('unchanged_pk3', PIN) != PIN:
        raise ValueError('Forest PK3 metadata mismatch')
    if pk.keys() != PIN.keys() or not pk[PATH] or sha256(pk[PATH]).hexdigest() != PIN[PATH]:
        raise ValueError(f'Forest PK3 paths or bytes differ: {list(pk)}')
    return pk


def check_zip(path, folder, payload):
    with ZipFile(path) as z:
        names = [n for n in z.namelist() if n.lower().endswith('.pk3')]
        if names != [folder+'/'+PATH] or z.read(names[0]) != payload[PATH]:
            raise ValueError(f'Unexpected PK3 ZIP entries: {names}')
