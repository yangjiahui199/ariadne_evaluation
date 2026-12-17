import unittest

from run_scripts.collector.platform_observations import projects_status_field


class StatusProjectionTests(unittest.TestCase):
    def test_plain_status_label_projects_original_field(self):
        command = 'dev_sim cd get task --json | python3 -c "import sys,json;d=json.load(sys.stdin);print(\'status\',d[\'status\'])"'
        self.assertTrue(projects_status_field(command))

    def test_colon_label_and_get_project_original_field(self):
        command = 'dev_sim cd get task --json | python3 -c "import sys,json;d=json.load(sys.stdin);print(\'status:\',d.get(\'status\'))"'
        self.assertTrue(projects_status_field(command))

    def test_literal_success_is_not_native_status_evidence(self):
        command = 'dev_sim cd get task --json | python3 -c "import sys,json;d=json.load(sys.stdin);print(\'status\',\'succeeded\')"'
        self.assertFalse(projects_status_field(command))

    def test_different_field_cannot_be_used_as_status(self):
        command = 'dev_sim cd get task --json | python3 -c "import sys,json;d=json.load(sys.stdin);print(\'status\',d[\'result\'])"'
        self.assertFalse(projects_status_field(command))


if __name__ == '__main__':
    unittest.main()
