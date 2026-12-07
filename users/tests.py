
from django.test import TestCase
from rest_framework.test import APIClient

from .models import User, Psicologo, ConvitePaciente


class ConvitePacienteTests(TestCase):

    def setUp(self):
        # Cria um usuário psicólogo para o teste
        self.user = User.objects.create_user(
            username='psicologo_teste',
            email='psicologo@teste.com',
            password='SenhaTeste123!',
            is_psicologo=True
        )

        # Cria o perfil profissional
        self.psicologo = Psicologo.objects.create(
            user=self.user,
            crp='CRP-TESTE-001',
            especialidade='Psicologia Clínica'
        )

        # Simula um cliente autenticado
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_psicologo_consegue_criar_convite(self):

        dados = {
            'nome': 'Maria',
            'sobrenome': 'Silva',
            'email': 'maria@teste.com'
        }

        response = self.client.post(
            '/api/convites/',
            dados,
            format='json'
        )

        # Verifica se a API retornou HTTP 201
        self.assertEqual(response.status_code, 201)

        # Verifica se o convite foi salvo no banco
        self.assertTrue(
            ConvitePaciente.objects.filter(
                psicologo=self.psicologo,
                email='maria@teste.com',
                status=ConvitePaciente.Status.PENDENTE
            ).exists()
        )
