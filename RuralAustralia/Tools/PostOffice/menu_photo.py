"""Import an in-game screenshot for the fifth map card. Only used at authoring time."""
from pathlib import Path
import unreal as u
src=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir()))/'PostOffice'/'WattleCreek.png'
assert src.is_file(),src
t=u.AssetImportTask()
t.filename=str(src)
t.destination_name='T_PostOffice'
t.destination_path='/Game/RuralMenu'
t.automated=True
t.replace_existing=True
t.save=True
u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
texture=u.load_asset('/Game/RuralMenu/T_PostOffice')
assert texture
texture.modify()
texture.set_editor_property('compression_no_alpha',True)
texture.set_editor_property('max_texture_size',1024)
texture.set_editor_property('never_stream',True)
texture.set_editor_property('srgb',True)
assert u.EditorAssetLibrary.save_loaded_asset(texture,False)
u.log('RA_POST Map card '+texture.get_path_name())
