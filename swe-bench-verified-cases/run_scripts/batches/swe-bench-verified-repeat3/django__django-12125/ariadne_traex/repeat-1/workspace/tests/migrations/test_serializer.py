from django.db import models
from django.db.migrations.writer import MigrationWriter
from django.test import SimpleTestCase


class Outer:
    class Inner(models.CharField):
        pass


class Thing:
    class State:
        pass


class InnerClassSerializerTests(SimpleTestCase):
    def test_serialize_field_with_inner_class(self):
        string, imports = MigrationWriter.serialize(Outer.Inner(max_length=20))
        self.assertEqual(
            string,
            'migrations.test_serializer.Outer.Inner(max_length=20)',
        )
        self.assertEqual(imports, {'import migrations.test_serializer'})

    def test_serialize_inner_class_reference(self):
        string, imports = MigrationWriter.serialize(Thing.State)
        self.assertEqual(
            string,
            'migrations.test_serializer.Thing.State',
        )
        self.assertEqual(imports, {'import migrations.test_serializer'})

    def test_serialize_inner_class_round_trip(self):
        for value in (Outer.Inner(max_length=20), Thing.State):
            string, imports = MigrationWriter.serialize(value)
            namespace = {}
            exec('%s\ntest_value_result = %s' % ('\n'.join(imports), string), namespace)
            result = namespace['test_value_result']
            if isinstance(value, models.Field):
                self.assertIs(result.__class__, value.__class__)
                self.assertEqual(result.max_length, value.max_length)
            else:
                self.assertIs(result, value)

    def test_serialize_top_level_class_unchanged(self):
        string, imports = MigrationWriter.serialize(Outer)
        self.assertEqual(string, 'migrations.test_serializer.Outer')
        self.assertEqual(imports, {'import migrations.test_serializer'})
