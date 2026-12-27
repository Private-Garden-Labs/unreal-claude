"""Import baked relief tiles. Card thumbnails and player position are separate."""
from pathlib import Path
import unreal as u
folder=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir()))/'PostOffice'
for i in range(1 if '-CatchmentOnly' in u.SystemLibrary.get_command_line() else 4):
    name=f'T_Atlas{i}'
    task=u.AssetImportTask()
    task.filename=str(folder/f'Atlas{i}.png')
    task.destination_name=name
    task.destination_path='/Game/RuralMenu'
    task.automated=True
    task.replace_existing=True
    task.save=True
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex=u.load_asset('/Game/RuralMenu/'+name)
    assert tex
    tex.modify()
    tex.set_editor_property('compression_no_alpha',True)
    tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_EDITOR_ICON)
    tex.set_editor_property('never_stream',True)
    tex.set_editor_property('srgb',True)
    assert u.EditorAssetLibrary.save_loaded_asset(tex,False)
    u.log('RA_POST '+tex.get_path_name())
