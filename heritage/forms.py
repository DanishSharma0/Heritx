"""Forms used on the website."""
from django import forms

from .models import Contribution, HeritageTrail, Review, Suggestion


class SuggestionForm(forms.ModelForm):
    """ModelForm for the Contact & Suggestion page. Saves into the Suggestion table."""

    class Meta:
        model = Suggestion
        fields = ['name', 'email', 'subject', 'message']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Your full name'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'you@example.com'}),
            'subject': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'What is your idea about?'}),
            'message': forms.Textarea(attrs={
                'class': 'form-control', 'rows': 5,
                'placeholder': 'Share your suggestion for preserving Indian culture...',
            }),
        }

    # ---- Custom validation (clean_<fieldname> methods) ----
    def clean_name(self):
        name = self.cleaned_data['name'].strip()
        if len(name) < 2:
            raise forms.ValidationError('Please enter at least 2 characters for your name.')
        if any(ch.isdigit() for ch in name):
            raise forms.ValidationError('Name should not contain numbers.')
        return name

    def clean_subject(self):
        subject = self.cleaned_data['subject'].strip()
        if len(subject) < 3:
            raise forms.ValidationError('Subject must be at least 3 characters long.')
        return subject

    def clean_message(self):
        message = self.cleaned_data['message'].strip()
        if len(message) < 10:
            raise forms.ValidationError('Message must be at least 10 characters long.')
        return message


class ReviewForm(forms.ModelForm):
    """Rating + comment form shown on festival and monument detail pages."""

    class Meta:
        model = Review
        fields = ['name', 'rating', 'comment']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Your name'}),
            'rating': forms.RadioSelect(attrs={'class': 'rating-input'}),
            'comment': forms.Textarea(attrs={
                'class': 'form-control', 'rows': 3,
                'placeholder': 'Share your experience or what you learnt (max 500 characters)',
            }),
        }
        labels = {'comment': 'Your review'}

    def clean_name(self):
        name = self.cleaned_data['name'].strip()
        if len(name) < 2:
            raise forms.ValidationError('Please enter at least 2 characters for your name.')
        return name

    def clean_comment(self):
        comment = self.cleaned_data['comment'].strip()
        if len(comment) < 10:
            raise forms.ValidationError('Review must be at least 10 characters long.')
        return comment


class QuizForm(forms.Form):
    """
    A form whose fields are created at run time - one radio-button question
    per QuizQuestion object passed in. Every question must be answered.
    """

    def __init__(self, *args, questions=(), **kwargs):
        super().__init__(*args, **kwargs)
        for number, question in enumerate(questions, start=1):
            self.fields[f'q_{question.pk}'] = forms.ChoiceField(
                label=f'{number}. {question.question}',
                choices=question.options(),
                widget=forms.RadioSelect,
                error_messages={'required': 'Please choose an answer for this question.'},
            )


class HeritageTrailForm(forms.ModelForm):
    class Meta:
        model = HeritageTrail
        fields = ['name']
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. Weekend in Rajasthan',
            }),
        }


class TrailAddForm(forms.Form):
    trail = forms.ModelChoiceField(
        queryset=HeritageTrail.objects.none(),
        label='Add to trail',
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    day_number = forms.IntegerField(
        min_value=1,
        initial=1,
        label='Day',
        widget=forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
    )

    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['trail'].queryset = HeritageTrail.objects.filter(user=user)


class ContributionForm(forms.ModelForm):
    class Meta:
        model = Contribution
        fields = [
            'name', 'email', 'target_type', 'target_name', 'contribution_type',
            'field_name', 'suggested_content', 'source_url',
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'target_type': forms.Select(attrs={'class': 'form-select'}),
            'target_name': forms.TextInput(attrs={'class': 'form-control'}),
            'contribution_type': forms.Select(attrs={'class': 'form-select'}),
            'field_name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Optional, e.g. visiting hours or history',
            }),
            'suggested_content': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 6,
                'placeholder': 'Share a correction or local story, with enough detail for review.',
            }),
            'source_url': forms.URLInput(attrs={
                'class': 'form-control',
                'placeholder': 'https://',
            }),
        }

    def clean_suggested_content(self):
        content = self.cleaned_data['suggested_content'].strip()
        if len(content) < 20:
            raise forms.ValidationError('Please provide at least 20 characters of detail.')
        return content
