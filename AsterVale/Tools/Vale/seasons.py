"""Migrate the shared parameter collection without rewriting old vectors."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).parent))
from climate import collection
from common import log

def main():
    source=collection()
    log(source.get_path_name())
    for item in source.get_editor_property("vector_parameters"):
        log(item.export_text())

if __name__=="__main__":
    main()
