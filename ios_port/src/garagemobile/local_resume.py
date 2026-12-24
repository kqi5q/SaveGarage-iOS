"""Remember the owner's local save across app process restarts.

Only a small validated reference is written; the original and edited save bytes
are never overwritten. A saved edit is reopened through the engine's existing
copy-on-open path, so later edits apply to the latest saved version.
"""
import json
import os
from pathlib import Path
import re
import secrets

_ID = re.compile(r'[0-9a-f]{24}')
_NAME = re.compile(r'SARC[0-9]{4}|memory\.dat')


class LocalResume:
    def __init__(self, engine):
        self.app = engine
        self.root = Path(engine.DATA) / 'decrypted-edits'
        self.marker = Path(engine.DATA) / 'ios-last-local.json'
        self.last = None

    def _folder(self, sid):
        if not isinstance(sid, str) or not _ID.fullmatch(sid):
            raise ValueError('Invalid local save reference')
        root = self.root.resolve()
        folder = root / sid
        if self.root.is_symlink() or folder.is_symlink() or not folder.is_dir() or folder.resolve().parent != root:
            raise ValueError('Invalid local save folder')
        return folder

    def _save(self, folder, name, edited=False):
        if not isinstance(name, str) or not _NAME.fullmatch(name):
            raise ValueError('Invalid local save name')
        image = 'sdimg_sce_sdmemory' if name == 'memory.dat' else 'sdimg_SAVEDATA' + name
        path = folder / 'edited' / name if edited else folder / 'dec' / image / name
        # A missing edited file is normal. Do not accept redirection out of the
        # private save folder or a stale/corrupt reference.
        if path.resolve() != path or not path.is_file() or not 0 < path.stat().st_size <= self.app.MAX_RECOVERY:
            raise ValueError('Invalid local save file')
        return path

    def capture(self, clear=False):
        app = self.app
        try:
            with app.LOCK:
                if not app.STATE.get('localEdit') or app.STATE.get('xboxCloudSession'):
                    if clear:
                        self.marker.unlink(missing_ok=True)
                        self.last = None
                    return False
                slots = app.STATE.get('slots') or []
                if len(slots) != 1:
                    return False
                session = Path(app.STATE['session']).resolve()
                folder = self._folder(session.name)
                name = slots[0]['inner']
                if session != folder:
                    return False
                self._save(folder, name)
                value = (folder.name, name)
                if self.last == value and self.marker.is_file():
                    return True
                temp = self.marker.with_name('.ios-last-local-' + secrets.token_hex(8))
                try:
                    temp.write_text(json.dumps({'session': value[0], 'name': value[1]}), 'utf-8')
                    os.replace(temp, self.marker)
                finally:
                    temp.unlink(missing_ok=True)
                self.last = value
                return True
        except (OSError, ValueError, KeyError, TypeError):
            return False

    def restore(self):
        app = self.app
        try:
            if not self.marker.is_file() or self.marker.is_symlink() or self.marker.stat().st_size > 1024:
                return False
            value = json.loads(self.marker.read_text('utf-8'))
            folder = self._folder(value.get('session'))
            name = value.get('name')
            original = self._save(folder, name)
            edited = folder / 'edited' / name
            # If Save edits wrote a complete new version, reopen that version
            # as the new baseline using the engine's official local-reopen path.
            latest = self._save(folder, name, edited=True) if edited.exists() else original
            data = latest.read_bytes()
            app.validate_recovery(data)
            try:
                saved_at = app.savetimes.checked((folder / app.SAVED_AT).read_text('ascii').strip())
            except (OSError, ValueError, UnicodeError):
                saved_at = None
            enc_folder = folder / app.ENC_DIR
            encrypted = enc_folder if (enc_folder / 'info.json').is_file() else None
            kept = app.platform_reload(folder)
            subtitle = (kept or {}).get('info', {}).get('title') or app.enc_title(enc_folder) or ''
            from_download = app.read_from_download(folder)
            with app.LOCK:
                if app.STATE.get('localEdit') or app.JOB['status'] == 'running':
                    return False
                if latest == edited:
                    app.open_decrypted(name, data, subtitle, kept, saved_at=saved_at, encrypted=encrypted,
                                        note_key=app.file_note_key(folder, name), from_download=from_download)
                else:
                    # No saved changes since last opening. Reuse the same
                    # private folder so restarts don't fill the phone with copies.
                    slot = app.read_slot(original.parent.name, original.parent, standalone=True)
                    if subtitle:
                        slot['subtitle'] = subtitle
                    slot['savedAt'] = saved_at
                    app.LOCAL_PREVIOUS.update({k: app.STATE.get(k) for k in app.SESSION_FIELDS})
                    app.STATE.update(localEdit=True, session=str(folder), slots=[slot],
                        user=None, users=[], title=None, fileCount=1, selectionId=secrets.token_hex(12),
                        entryId=None, readyToUpload=False, skipped=[], reuseSummary=None,
                        platform=(kept or {}).get('info'), encrypted=app.enc_public(folder),
                        titleCopy=None, removedSaves=[], localFrom=app.local_from(from_download))
                    app.CACHE.clear()
                self.capture()
            return True
        except Exception as exc:
            # Never delete user's files, and never block startup if a previous
            # local save was removed, corrupted or storage is unavailable.
            print('SAVEGARAGE_LOCAL_RESUME: ' + type(exc).__name__, flush=True)
            return False
