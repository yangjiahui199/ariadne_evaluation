from django import forms
from django.test import TestCase

from .models import Article, Publication


class ArticleUnionForm(forms.ModelForm):
    publications = forms.ModelMultipleChoiceField(
        Publication.objects.filter(pk__lte=2).order_by().union(
            Publication.objects.filter(pk__gt=5).order_by()
        ),
        required=False,
    )

    class Meta:
        model = Article
        fields = ['headline', 'publications']


class ArticleOrForm(forms.ModelForm):
    publications = forms.ModelMultipleChoiceField(
        Publication.objects.filter(pk__lte=2) | Publication.objects.filter(pk__gt=5),
        required=False,
    )

    class Meta:
        model = Article
        fields = ['headline', 'publications']


class ModelMultipleChoiceFieldCombinedQueryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.publications = [
            Publication.objects.create(title='Publication %d' % i)
            for i in range(1, 8)
        ]

    def test_form_displays_matching_publications(self):
        form = ArticleUnionForm()
        expected = [
            self.publications[0],
            self.publications[1],
            self.publications[5],
            self.publications[6],
        ]
        self.assertEqual(
            {choice[0].value for choice in form.fields['publications'].choices},
            {publication.pk for publication in expected},
        )

    def test_empty_submission_adds_no_publications(self):
        for form_class in (ArticleUnionForm, ArticleOrForm):
            with self.subTest(form_class=form_class.__name__):
                form = form_class(data={'headline': 'Article'})
                self.assertTrue(form.is_valid(), form.errors)
                article = form.save()
                self.assertEqual(list(article.publications.all()), [])
