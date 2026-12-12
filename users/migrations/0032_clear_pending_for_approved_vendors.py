from django.db import migrations


def clear_pending(apps, schema_editor):
    """Lève l'attente des vendeurs déjà approuvés et vérifiés.

    User.save() annulait la remise à False faite par les vues d'approbation :
    des vendeurs approuvés restaient bloqués à la création de produits.
    """
    User = apps.get_model('users', 'User')
    User.objects.filter(
        is_seller_pending=True,
        vendor_profile__status='approved',
        vendor_profile__verification_status='verified',
    ).update(is_seller_pending=False)


class Migration(migrations.Migration):

    dependencies = [
        ('users', '0031_onetimepassword_is_used'),
    ]

    operations = [
        migrations.RunPython(clear_pending, migrations.RunPython.noop),
    ]
