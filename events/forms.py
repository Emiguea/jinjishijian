from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import User, Event


class RegisterForm(UserCreationForm):
    role = forms.ChoiceField(choices=User.ROLE_CHOICES, label='角色')

    class Meta:
        model = User
        fields = ['username', 'role', 'password1', 'password2']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'form-control')


class EventForm(forms.ModelForm):
    class Meta:
        model = Event
        fields = ['title', 'event_type', 'urgency', 'area', 'location', 'description']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'event_type': forms.Select(attrs={'class': 'form-select'}),
            'urgency': forms.Select(attrs={'class': 'form-select'}),
            'area': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '如：朝阳区、浦东新区'}),
            'location': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
        }


VALID_TRANSITIONS = {
    'pending': [('processing', '处理中')],
    'processing': [('resolved', '已解决')],
}


class EventNoteForm(forms.Form):
    note = forms.CharField(
        label='处理备注',
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': '请输入处理备注说明...'}),
    )
    new_status = forms.ChoiceField(
        label='更新状态',
        choices=[],
        widget=forms.Select(attrs={'class': 'form-select'}),
    )

    def __init__(self, *args, current_status='processing', **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['new_status'].choices = VALID_TRANSITIONS.get(current_status, [])
