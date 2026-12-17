import enum

from django.db import models
from django.db.migrations.writer import MigrationWriter
from django.test import SimpleTestCase


class Outer:
    class Inner(models.CharField):
        pass


class Thing:
    class State(enum.Enum):
        NEW = 'N'
        DONE = 'D'


class EnumField(models.CharField):
    def __init__(self, *args, enum=None, **kwargs):
        self.enum = enum
        super().__init__(*args, **kwargs)

    def deconstruct(self):
        name, path, args, kwargs = super().deconstruct()
        kwargs['enum'] = self.enum
        return name, path, args, kwargs


class InnerClassSerializationTests(SimpleTestCase):
    def serialize_round_trip(self, value):
        string, imports = MigrationWriter.serialize(value)
        d = {}
        exec('%s\ntest_value_result = %s' % ('\n'.join(imports), string), globals(), d)
        return d['test_value_result']

    def test_serialize_field_inner_class(self):
        field = Outer.Inner(max_length=20)
        string, imports = MigrationWriter.serialize(field)
        self.assertEqual(
            string,
            'migrations.test_serializer.Outer.Inner(max_length=20)',
        )
        self.assertEqual(imports, {'import migrations.test_serializer'})
        new_field = self.serialize_round_trip(field)
        self.assertIs(type(new_field), Outer.Inner)
        self.assertEqual(new_field.max_length, 20)

    def test_serialize_inner_class_type(self):
        string, imports = MigrationWriter.serialize(Thing.State)
        self.assertEqual(string, 'migrations.test_serializer.Thing.State')
        self.assertEqual(imports, {'import migrations.test_serializer'})
        self.assertIs(self.serialize_round_trip(Thing.State), Thing.State)

    def test_serialize_field_with_inner_class_argument(self):
        field = EnumField(enum=Thing.State, max_length=20)
        string, imports = MigrationWriter.serialize(field)
        self.assertEqual(
            string,
            'migrations.test_serializer.EnumField('
            'enum=migrations.test_serializer.Thing.State, max_length=20)',
        )
        self.assertEqual(imports, {'import migrations.test_serializer'})
        new_field = self.serialize_round_trip(field)
        self.assertIs(type(new_field), EnumField)
        self.assertIs(new_field.enum, Thing.State)
