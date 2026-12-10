
import uuid
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from rest_framework.test import APIClient

from .models import (
    User,
    Psicologo,
    Paciente,
    ConvitePaciente,
    SolicitacaoConexao,
    VinculoPaciente,
    Notificacao
)


class ConvitePacienteTests(TestCase):

    def setUp(self):
        # Cria um usuário psicólogo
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

        # Cliente autenticado como psicólogo
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    # TESTES DE CONVITES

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

        self.assertEqual(response.status_code, 201)

        self.assertTrue(
            ConvitePaciente.objects.filter(
                psicologo=self.psicologo,
                email='maria@teste.com',
                status=ConvitePaciente.Status.PENDENTE
            ).exists()
        )

    def test_impede_convite_duplicado(self):
        dados = {
            'nome': 'Maria',
            'sobrenome': 'Silva',
            'email': 'maria@teste.com'
        }

        primeira_resposta = self.client.post(
            '/api/convites/',
            dados,
            format='json'
        )

        self.assertEqual(primeira_resposta.status_code, 201)

        segunda_resposta = self.client.post(
            '/api/convites/',
            dados,
            format='json'
        )

        self.assertEqual(segunda_resposta.status_code, 400)

        quantidade = ConvitePaciente.objects.filter(
            psicologo=self.psicologo,
            email='maria@teste.com',
            status=ConvitePaciente.Status.PENDENTE
        ).count()

        self.assertEqual(quantidade, 1)

    def test_psicologo_consegue_cancelar_proprio_convite(self):
        convite = ConvitePaciente.objects.create(
            psicologo=self.psicologo,
            nome='Maria',
            sobrenome='Silva',
            email='maria@teste.com'
        )

        response = self.client.post(
            f'/api/convites/{convite.id}/cancelar/'
        )

        self.assertEqual(response.status_code, 200)

        convite.refresh_from_db()

        self.assertEqual(
            convite.status,
            ConvitePaciente.Status.CANCELADO
        )

    def test_nao_consegue_cancelar_convite_de_outro_psicologo(self):
        outro_user = User.objects.create_user(
            username='outro_psicologo',
            email='outro@teste.com',
            password='SenhaTeste123!',
            is_psicologo=True
        )

        outro_psicologo = Psicologo.objects.create(
            user=outro_user,
            crp='CRP-TESTE-002',
            especialidade='Psicologia Clínica'
        )

        convite = ConvitePaciente.objects.create(
            psicologo=outro_psicologo,
            nome='João',
            sobrenome='Silva',
            email='joao@teste.com'
        )

        response = self.client.post(
            f'/api/convites/{convite.id}/cancelar/'
        )

        self.assertEqual(response.status_code, 404)

        convite.refresh_from_db()

        self.assertEqual(
            convite.status,
            ConvitePaciente.Status.PENDENTE
        )

    def test_nao_consegue_cancelar_convite_ja_cancelado(self):
        convite = ConvitePaciente.objects.create(
            psicologo=self.psicologo,
            nome='Maria',
            sobrenome='Silva',
            email='maria@teste.com',
            status=ConvitePaciente.Status.CANCELADO
        )

        response = self.client.post(
            f'/api/convites/{convite.id}/cancelar/'
        )

        self.assertEqual(response.status_code, 400)

    def test_pode_criar_novo_convite_apos_cancelamento(self):
        convite = ConvitePaciente.objects.create(
            psicologo=self.psicologo,
            nome='Maria',
            sobrenome='Silva',
            email='maria@teste.com'
        )

        self.client.post(
            f'/api/convites/{convite.id}/cancelar/'
        )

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

        self.assertEqual(response.status_code, 201)

    def test_impede_finalizacao_com_token_invalido(self):
        dados = {
            'token': str(uuid.uuid4()),
            'username': 'maria_teste',
            'password': 'SenhaTeste123!'
        }

        response = self.client.post(
            '/api/convites/finalizar/',
            dados,
            format='json'
        )

        self.assertEqual(response.status_code, 400)

    def test_impede_finalizacao_com_convite_expirado(self):
        convite = ConvitePaciente.objects.create(
            psicologo=self.psicologo,
            nome='Maria',
            sobrenome='Silva',
            email='maria@teste.com',
            expira_em=timezone.now() - timedelta(days=1)
        )

        dados = {
            'token': str(convite.token),
            'username': 'maria_teste',
            'password': 'SenhaTeste123!'
        }

        response = self.client.post(
            '/api/convites/finalizar/',
            dados,
            format='json'
        )

        self.assertEqual(response.status_code, 400)

        convite.refresh_from_db()

        self.assertEqual(
            convite.status,
            ConvitePaciente.Status.PENDENTE
        )

    def test_impede_reutilizar_convite_ja_aceito(self):
        convite = ConvitePaciente.objects.create(
            psicologo=self.psicologo,
            nome='Maria',
            sobrenome='Silva',
            email='maria@teste.com',
            status=ConvitePaciente.Status.ACEITO
        )

        dados = {
            'token': str(convite.token),
            'username': 'maria_teste',
            'password': 'SenhaTeste123!'
        }

        response = self.client.post(
            '/api/convites/finalizar/',
            dados,
            format='json'
        )

        self.assertEqual(response.status_code, 400)

    def test_paciente_consegue_finalizar_cadastro_por_convite(self):
        convite = ConvitePaciente.objects.create(
            psicologo=self.psicologo,
            nome='Maria',
            sobrenome='Silva',
            email='maria@teste.com'
        )

        dados = {
            'token': str(convite.token),
            'username': 'maria_teste',
            'password': 'SenhaTeste123!'
        }

        response = self.client.post(
            '/api/convites/finalizar/',
            dados,
            format='json'
        )

        self.assertEqual(response.status_code, 201)

        usuario = User.objects.get(username='maria_teste')

        self.assertEqual(usuario.email, 'maria@teste.com')
        self.assertEqual(usuario.first_name, 'Maria')
        self.assertEqual(usuario.last_name, 'Silva')
        self.assertTrue(usuario.is_paciente)

        paciente = usuario.perfil_paciente

        self.assertEqual(
            paciente.psicologo,
            self.psicologo
        )

        convite.refresh_from_db()

        self.assertEqual(
            convite.status,
            ConvitePaciente.Status.ACEITO
        )

        self.assertIsNotNone(convite.aceito_em)

    # NOVOS TESTES DE PERMISSÕES

    def test_usuario_sem_login_nao_consegue_criar_convite(self):
        cliente = APIClient()

        dados = {
            'nome': 'Maria',
            'sobrenome': 'Silva',
            'email': 'maria@teste.com'
        }

        response = cliente.post(
            '/api/convites/',
            dados,
            format='json'
        )

        self.assertEqual(response.status_code, 401)

        self.assertEqual(
            ConvitePaciente.objects.count(),
            0
        )

    def test_paciente_nao_consegue_criar_convite(self):
        usuario_paciente = User.objects.create_user(
            username='paciente_teste',
            email='paciente@teste.com',
            password='SenhaTeste123!',
            is_paciente=True
        )

        Paciente.objects.create(
            user=usuario_paciente
        )

        cliente = APIClient()
        cliente.force_authenticate(user=usuario_paciente)

        dados = {
            'nome': 'João',
            'sobrenome': 'Silva',
            'email': 'joao@teste.com'
        }

        response = cliente.post(
            '/api/convites/',
            dados,
            format='json'
        )

        self.assertEqual(response.status_code, 403)

        self.assertEqual(
            ConvitePaciente.objects.count(),
            0
        )

    def test_psicologo_nao_consegue_criar_solicitacao_como_paciente(self):
        dados = {
            'psicologo': self.psicologo.id
        }

        response = self.client.post(
            '/api/solicitacoes/',
            dados,
            format='json'
        )

        self.assertEqual(response.status_code, 403)

        self.assertEqual(
            SolicitacaoConexao.objects.count(),
            0
        )

    def test_psicologo_nao_visualiza_solicitacoes_de_outro_psicologo(self):
        # Cria outro psicólogo
        outro_user = User.objects.create_user(
            username='psicologo_b',
            email='psicologo_b@teste.com',
            password='SenhaTeste123!',
            is_psicologo=True
        )

        outro_psicologo = Psicologo.objects.create(
            user=outro_user,
            crp='CRP-TESTE-003',
            especialidade='Psicologia Clínica'
        )

        # Cria um paciente
        usuario_paciente = User.objects.create_user(
            username='paciente_lista',
            email='paciente_lista@teste.com',
            password='SenhaTeste123!',
            is_paciente=True
        )

        paciente = Paciente.objects.create(
            user=usuario_paciente
        )

        # Cria solicitação destinada ao psicólogo B
        SolicitacaoConexao.objects.create(
            psicologo=outro_psicologo,
            paciente=paciente
        )

        # O psicólogo A tenta listar as solicitações
        response = self.client.get(
            '/api/solicitacoes/recebidas/'
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            len(response.data),
            0
        )
class EncerramentoVinculoTests(TestCase):

    def setUp(self):
        # Cria o psicólogo
        self.user_psicologo = User.objects.create_user(
            username='psicologo_teste',
            email='psicologo@teste.com',
            password='SenhaTeste123!',
            is_psicologo=True
        )

        self.psicologo = Psicologo.objects.create(
            user=self.user_psicologo,
            crp='CRP-ENC-001',
            especialidade='Psicologia Clínica'
        )

        # Cria o paciente
        self.user_paciente = User.objects.create_user(
            username='paciente_teste',
            email='paciente@teste.com',
            password='SenhaTeste123!',
            is_paciente=True
        )

        self.paciente = Paciente.objects.create(
            user=self.user_paciente,
            psicologo=self.psicologo
        )

        # Cria o vínculo ativo
        self.vinculo = VinculoPaciente.objects.create(
            paciente=self.paciente,
            psicologo=self.psicologo
        )

        # Clientes autenticados
        self.cliente_paciente = APIClient()
        self.cliente_paciente.force_authenticate(
            user=self.user_paciente
        )

        self.cliente_psicologo = APIClient()
        self.cliente_psicologo.force_authenticate(
            user=self.user_psicologo
        )

    def test_paciente_consegue_encerrar_vinculo(self):
        response = self.cliente_paciente.post(
            '/api/pacientes/vinculo/encerrar/',
            {'motivo': 'Desejo encerrar o acompanhamento.'},
            format='json'
        )

        self.assertEqual(response.status_code, 200)

        self.vinculo.refresh_from_db()
        self.paciente.refresh_from_db()

        self.assertEqual(
            self.vinculo.status,
            VinculoPaciente.Status.ENCERRADO
        )

        self.assertEqual(
            self.vinculo.encerrado_por,
            VinculoPaciente.EncerradoPor.PACIENTE
        )

        self.assertIsNone(self.paciente.psicologo)

        self.assertTrue(
            Notificacao.objects.filter(
                destinatario=self.user_psicologo,
                tipo=Notificacao.Tipo.VINCULO_ENCERRADO
            ).exists()
        )

    def test_psicologo_consegue_encerrar_vinculo(self):
        response = self.cliente_psicologo.post(
            f'/api/psicologos/pacientes/{self.paciente.id}/encerrar-vinculo/',
            {'motivo': 'Encerramento do acompanhamento.'},
            format='json'
        )

        self.assertEqual(response.status_code, 200)

        self.vinculo.refresh_from_db()
        self.paciente.refresh_from_db()

        self.assertEqual(
            self.vinculo.status,
            VinculoPaciente.Status.ENCERRADO
        )

        self.assertEqual(
            self.vinculo.encerrado_por,
            VinculoPaciente.EncerradoPor.PSICOLOGO
        )

        self.assertIsNone(self.paciente.psicologo)

        self.assertTrue(
            Notificacao.objects.filter(
                destinatario=self.user_paciente,
                tipo=Notificacao.Tipo.VINCULO_ENCERRADO
            ).exists()
        )


    def test_outro_usuario_nao_consegue_encerrar_vinculo(self):
        outro_usuario = User.objects.create_user(
            username='outro_paciente',
            email='outro@teste.com',
            password='SenhaTeste123!',
            is_paciente=True
        )

        Paciente.objects.create(user=outro_usuario)

        cliente = APIClient()
        cliente.force_authenticate(user=outro_usuario)

        response = cliente.post(
            '/api/pacientes/vinculo/encerrar/',
            format='json'
        )

        self.assertEqual(response.status_code, 400)

        self.vinculo.refresh_from_db()

        self.assertEqual(
            self.vinculo.status,
            VinculoPaciente.Status.ATIVO
        )

    def test_nao_consegue_encerrar_vinculo_ja_encerrado(self):
        response = self.cliente_paciente.post(
            '/api/pacientes/vinculo/encerrar/',
            format='json'
        )

        self.assertEqual(response.status_code, 200)

        segunda_resposta = self.cliente_paciente.post(
            '/api/pacientes/vinculo/encerrar/',
            format='json'
        )

        self.assertEqual(segunda_resposta.status_code, 400)

        self.assertEqual(
            Notificacao.objects.filter(
                destinatario=self.user_psicologo,
                tipo=Notificacao.Tipo.VINCULO_ENCERRADO
            ).count(),
            1
        )

    def test_psicologo_nao_consegue_encerrar_vinculo_de_outro(self):
        outro_user = User.objects.create_user(
            username='outro_psicologo',
            email='outro_psicologo@teste.com',
            password='SenhaTeste123!',
            is_psicologo=True
        )

        outro_psicologo = Psicologo.objects.create(
            user=outro_user,
            crp='CRP-OUTRO-001',
            especialidade='Psicologia Clínica'
        )

        cliente = APIClient()
        cliente.force_authenticate(user=outro_user)

        response = cliente.post(
            f'/api/psicologos/pacientes/{self.paciente.id}/encerrar-vinculo/',
            format='json'
        )

        self.assertEqual(response.status_code, 404)

        self.vinculo.refresh_from_db()

        self.assertEqual(
            self.vinculo.status,
            VinculoPaciente.Status.ATIVO
        )

        self.assertFalse(
            Notificacao.objects.filter(
                destinatario=self.user_paciente
            ).exists()
        )