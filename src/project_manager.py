import os
import json
import hashlib
from pathlib import Path

class ProjectManager:
    def __init__(self, base_dir="output/projects"):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _get_project_path(self, project_name):
        return self.base_dir / project_name

    def list_projects(self):
        """Returns a list of all project names available in the filesystem."""
        if not self.base_dir.exists():
            return []
        return [d.name for d in self.base_dir.iterdir() if d.is_dir()]

    def list_versions(self, project_name):
        """Returns a list of all versions (V1, V2, etc.) for a project."""
        project_path = self._get_project_path(project_name)
        if not project_path.exists():
            return []
        # Expect version folders like 'v1', 'v2' ...
        versions = [v.name for v in project_path.iterdir() if v.is_dir() and v.name.startswith("v")]
        return sorted(versions, key=lambda x: int(x[1:]))

    def get_file_hash(self, file_path):
        """Calculates the SHA-256 hash of a file."""
        sha256_hash = hashlib.sha256()
        with open(file_path, "rb") as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()

    def find_version_by_hash(self, project_name, file_hash):
        """Checks if a document with the same hash already exists in the project."""
        project_path = self._get_project_path(project_name)
        if not project_path.exists():
            return None
            
        for version_dir in project_path.iterdir():
            if not version_dir.is_dir():
                continue
            metadata_path = version_dir / "metadata.json"
            if metadata_path.exists():
                with open(metadata_path, "r") as f:
                    metadata = json.load(f)
                    if metadata.get("file_hash") == file_hash:
                        return version_dir.name
        return None

    def save_version(self, project_name, version, data, file_hash=None, source_name=None):
        """Saves project state (analysis, test cases, metadata) to a version folder."""
        version_dir = self._get_project_path(project_name) / version
        version_dir.mkdir(parents=True, exist_ok=True)
        
        # Save main data
        data_path = version_dir / "state.json"
        with open(data_path, "w") as f:
            json.dump(data, f, indent=4)
            
        # Save metadata for duplicate detection and UI info
        metadata = {
            "version": version,
            "file_hash": file_hash,
            "source_name": source_name,
            "timestamp": os.path.getmtime(data_path) if os.path.exists(data_path) else None
        }
        with open(version_dir / "metadata.json", "w") as f:
            json.dump(metadata, f, indent=4)
            
        return version_dir

    def load_version(self, project_name, version):
        """Loads project state from a version folder."""
        version_dir = self._get_project_path(project_name) / version
        data_path = version_dir / "state.json"
        metadata_path = version_dir / "metadata.json"
        
        if not data_path.exists():
            return None, None
            
        with open(data_path, "r") as f:
            data = json.load(f)
        
        metadata = {}
        if metadata_path.exists():
            with open(metadata_path, "r") as f:
                metadata = json.load(f)
                
        return data, metadata
    def delete_version(self, project_name, version):
        """Deletes a specific version and its files."""
        version_dir = self._get_project_path(project_name) / version
        if version_dir.exists():
            import shutil
            shutil.rmtree(version_dir)
            return True
        return False

    def delete_project(self, project_name):
        """Deletes an entire project and all its versions."""
        project_path = self._get_project_path(project_name)
        if project_path.exists():
            import shutil
            shutil.rmtree(project_path)
            return True
        return False
