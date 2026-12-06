from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField
from wtforms.validators import InputRequired, Email, Length, EqualTo, ValidationError

from models import User


class RegisterForm(FlaskForm):
    email = StringField(
        'Email',
        validators=[InputRequired(message="Enter your email address."),
                    Email(message="Enter a valid email address, such as name@tup.edu.ph."),
                    Length(max=50)],
        description="Your school email address")
    password = PasswordField(
        'Password',
        validators=[InputRequired(message="Create a password."),
                    Length(min=8, max=128, message="Use at least 8 characters.")])
    confirm_password = PasswordField(
        'Confirm password',
        validators=[InputRequired(message="Re-enter your password."),
                    EqualTo('password', message="The two passwords do not match.")])
    submit = SubmitField('Create account')

    def validate_email(self, field):
        email = (field.data or '').strip().lower()
        if User.query.filter_by(email=email).first():
            raise ValidationError("That email is already registered. Sign in instead.")


class LoginForm(FlaskForm):
    email = StringField('Email', validators=[InputRequired(message="Enter your email address."),
                                             Email(message="Enter a valid email address.")])
    password = PasswordField('Password', validators=[InputRequired(message="Enter your password.")])
    submit = SubmitField('Sign in')