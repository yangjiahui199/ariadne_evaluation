import operator

from django import forms
from django.db.models.query import EmptyQuerySet
from django.test import TestCase, skipUnlessDBFeature

from .models import Number


class QuerySetSetOperationNoneTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        Number.objects.bulk_create(Number(num=i, other_num=10 - i) for i in range(10))

    def assertNumbersEqual(self, queryset, expected_numbers, ordered=True):
        self.assertQuerysetEqual(queryset, expected_numbers, operator.attrgetter('num'), ordered)

    def test_union_none(self):
        qs1 = Number.objects.filter(num__lte=1)
        qs2 = Number.objects.filter(num__gte=8)
        self.assertNumbersEqual(qs1.union(qs2).none(), [])

    @skipUnlessDBFeature('supports_select_intersection')
    def test_intersection_none(self):
        qs1 = Number.objects.filter(num__lte=5)
        qs2 = Number.objects.filter(num__gte=5)
        self.assertNumbersEqual(qs1.intersection(qs2).none(), [])

    @skipUnlessDBFeature('supports_select_difference')
    def test_difference_none(self):
        qs1 = Number.objects.filter(num__lte=5)
        qs2 = Number.objects.filter(num__lte=4)
        self.assertNumbersEqual(qs1.difference(qs2).none(), [])

    def test_none_combined_queryset_is_empty_queryset(self):
        qs = Number.objects.filter(num__lte=1).union(Number.objects.filter(num__gte=8))
        empty = qs.none()
        self.assertIsInstance(empty, EmptyQuerySet)
        self.assertEqual(empty.count(), 0)
        self.assertFalse(empty.exists())
        self.assertEqual(list(empty.values_list('num', flat=True)), [])

    def test_none_combined_queryset_does_not_change_source_querysets(self):
        qs1 = Number.objects.filter(num__lte=1)
        qs2 = Number.objects.filter(num__gte=8)
        combined = qs1.union(qs2)
        self.assertNumbersEqual(combined.none(), [])
        # The combined queryset and its source querysets are left untouched.
        self.assertNumbersEqual(combined, [0, 1, 8, 9], ordered=False)
        self.assertNumbersEqual(qs1, [0, 1], ordered=False)
        self.assertNumbersEqual(qs2, [8, 9], ordered=False)

    def test_none_combined_queryset_keeps_combined_semantics(self):
        qs1 = Number.objects.filter(num__lte=1)
        qs2 = Number.objects.filter(num__gte=8)
        combined = qs1.union(qs2)
        # An empty queryset behaves as the identity/annihilator as usual.
        self.assertNumbersEqual(combined.none().union(qs2), [8, 9], ordered=False)
        self.assertNumbersEqual(qs1.union(combined.none()), [0, 1], ordered=False)
        self.assertNumbersEqual(combined.none().difference(qs2), [])

    def test_model_multiple_choice_field_none(self):
        qs = Number.objects.filter(num__lte=1).union(Number.objects.filter(num__gte=8))
        field = forms.ModelMultipleChoiceField(qs, required=False)
        # The form choices only contain the matching objects.
        self.assertEqual(
            {str(pk) for pk, _ in field.choices},
            {str(n.pk) for n in qs},
        )
        # Empty submission returns an empty queryset, like an OR'ed queryset.
        empty_value = field.clean([])
        self.assertIsInstance(empty_value, EmptyQuerySet)
        self.assertEqual(list(empty_value), [])
        or_qs = Number.objects.filter(num__lte=1) | Number.objects.filter(num__gte=8)
        or_field = forms.ModelMultipleChoiceField(or_qs, required=False)
        self.assertEqual(list(or_field.clean([])), [])
