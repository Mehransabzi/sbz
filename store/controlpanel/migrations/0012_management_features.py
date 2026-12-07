import django.core.validators
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('orders', '0002_order_user_alter_order_address_alter_order_city_and_more'),
        ('store_controlpanel', '0011_siteconfiguration_price_notice'),
    ]

    operations = [
        migrations.CreateModel(
            name='BaleConfiguration',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('token_encrypted', models.TextField(blank=True, editable=False)),
                ('chat_id', models.CharField(blank=True, max_length=32)),
            ],
        ),
        migrations.CreateModel(
            name='Employee',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=120, verbose_name='نام و نام خانوادگی')),
                ('phone', models.CharField(max_length=24, verbose_name='موبایل')),
            ],
            options={
                'ordering': ('name', 'pk'),
            },
        ),
        migrations.CreateModel(
            name='OrderAdministration',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('payment_method', models.CharField(blank=True, max_length=80, verbose_name='روش پرداخت')),
                ('payment_status', models.CharField(blank=True, choices=[('unpaid', 'پرداخت نشده'), ('partial', 'پرداخت بخشی'), ('paid', 'پرداخت شده'), ('refunded', 'برگشت داده شده')], max_length=16, verbose_name='وضعیت پرداخت')),
                ('shipping_method', models.CharField(blank=True, max_length=80, verbose_name='روش ارسال')),
                ('tracking_code', models.CharField(blank=True, max_length=100, verbose_name='کد رهگیری')),
                ('order', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='administration', to='orders.order')),
            ],
        ),
        migrations.CreateModel(
            name='EmployeePayment',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('amount', models.DecimalField(decimal_places=0, max_digits=18, validators=[django.core.validators.MinValueValidator(1)], verbose_name='مبلغ (ریال)')),
                ('paid_on', models.DateField(db_index=True, verbose_name='تاریخ پرداخت')),
                ('kind', models.CharField(choices=[('salary', 'حقوق'), ('advance', 'مساعده'), ('bonus', 'پاداش'), ('other', 'سایر')], max_length=12, verbose_name='نوع پرداخت')),
                ('note', models.CharField(blank=True, max_length=300, verbose_name='توضیح کوتاه')),
                ('employee', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='payments', to='store_controlpanel.employee', verbose_name='کارمند')),
            ],
            options={
                'ordering': ('-paid_on', '-pk'),
                'constraints': [models.CheckConstraint(condition=models.Q(('amount__gt', 0)), name='employee_payment_positive')],
            },
        ),
    ]
