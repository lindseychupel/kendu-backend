
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import status
from rest_framework.generics import CreateAPIView, ListAPIView
from rest_framework.permissions import (
    AllowAny,
    IsAuthenticated,
    BasePermission
)
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import ValidationError

from .models import (
    Psicologo,
    Paciente,
    ConvitePaciente,
    SolicitacaoConexao,
    VinculoPaciente,
    Notificacao
)

from .serializers import (
    PsicologoSerializer,
    PacienteSerializer,
    ConvitePacienteSerializer,
    FinalizarCadastroPacienteSerializer,
    SolicitacaoConexaoSerializer,
    PacienteListaSerializer
)


# PERMISSÕES

class IsPsicologo(BasePermission):

    def has_permission(self, request, view):
        return (
            request.user.is_authenticated
            and hasattr(request.user, 'perfil_psicologo')
        )


class IsPaciente(BasePermission):

    def has_permission(self, request, view):
        return (
            request.user.is_authenticated
            and hasattr(request.user, 'perfil_paciente')
        )


# FUNÇÃO PARA ENCERRAR O VÍNCULO

def encerrar_vinculo(vinculo, encerrado_por, motivo=''):

    paciente = vinculo.paciente
    psicologo = vinculo.psicologo

    # Atualiza o histórico
    vinculo.status = VinculoPaciente.Status.ENCERRADO
    vinculo.encerrado_em = timezone.now()
    vinculo.encerrado_por = encerrado_por
    vinculo.motivo_encerramento = motivo

    vinculo.save(
        update_fields=[
            'status',
            'encerrado_em',
            'encerrado_por',
            'motivo_encerramento'
        ]
    )

    # Remove o vínculo atual do paciente
    paciente.psicologo = None

    paciente.save(
        update_fields=['psicologo']
    )

    # Define quem receberá a notificação
    if encerrado_por == VinculoPaciente.EncerradoPor.PACIENTE:

        destinatario = psicologo.user
        nome = 'O paciente'

    else:

        destinatario = paciente.user
        nome = 'O psicólogo'

    # Cria a notificação
    Notificacao.objects.create(
        destinatario=destinatario,
        tipo=Notificacao.Tipo.VINCULO_ENCERRADO,
        titulo='Vínculo encerrado',
        mensagem=f'{nome} encerrou o vínculo profissional.'
    )


# CADASTRO DO PSICÓLOGO

class PsicologoCreateView(CreateAPIView):

    queryset = Psicologo.objects.all()
    serializer_class = PsicologoSerializer
    permission_classes = [AllowAny]


# CADASTRO INDEPENDENTE DO PACIENTE

class PacienteCreateView(CreateAPIView):

    queryset = Paciente.objects.all()
    serializer_class = PacienteSerializer
    permission_classes = [AllowAny]


# CRIAÇÃO DE CONVITE PELO PSICÓLOGO

class ConvitePacienteCreateView(CreateAPIView):

    queryset = ConvitePaciente.objects.all()
    serializer_class = ConvitePacienteSerializer
    permission_classes = [IsAuthenticated, IsPsicologo]

    def perform_create(self, serializer):
        serializer.save(
            psicologo=self.request.user.perfil_psicologo
        )


# FINALIZAÇÃO DO CADASTRO POR CONVITE

class FinalizarCadastroPacienteView(CreateAPIView):

    queryset = ConvitePaciente.objects.all()
    serializer_class = FinalizarCadastroPacienteSerializer
    permission_classes = [AllowAny]


# SOLICITAÇÃO DE CONEXÃO PELO PACIENTE

class SolicitacaoConexaoCreateView(CreateAPIView):

    queryset = SolicitacaoConexao.objects.all()
    serializer_class = SolicitacaoConexaoSerializer
    permission_classes = [IsAuthenticated, IsPaciente]

    def perform_create(self, serializer):
        serializer.save(
            paciente=self.request.user.perfil_paciente
        )


# LISTAR SOLICITAÇÕES RECEBIDAS PELO PSICÓLOGO

class SolicitacaoConexaoListView(ListAPIView):

    serializer_class = SolicitacaoConexaoSerializer
    permission_classes = [IsAuthenticated, IsPsicologo]

    def get_queryset(self):
        return SolicitacaoConexao.objects.filter(
            psicologo=self.request.user.perfil_psicologo
        )


# ACEITAR OU RECUSAR SOLICITAÇÃO

class SolicitacaoConexaoResponderView(APIView):

    permission_classes = [IsAuthenticated, IsPsicologo]

    @transaction.atomic
    def post(self, request, pk):

        solicitacao = get_object_or_404(
            SolicitacaoConexao.objects.select_for_update(),
            pk=pk,
            psicologo=request.user.perfil_psicologo
        )

        if solicitacao.status != SolicitacaoConexao.Status.PENDENTE:
            raise ValidationError(
                'Esta solicitação já foi respondida.'
            )

        acao = request.data.get('acao')

        if acao == 'aceitar':

            paciente = get_object_or_404(
                Paciente.objects.select_for_update(),
                pk=solicitacao.paciente_id
            )

            if paciente.psicologo_id is not None:
                raise ValidationError(
                    'Este paciente já possui um psicólogo vinculado.'
                )

            paciente.psicologo = solicitacao.psicologo

            paciente.save(
                update_fields=['psicologo']
            )

            VinculoPaciente.objects.create(
                paciente=paciente,
                psicologo=solicitacao.psicologo
            )

            solicitacao.status = SolicitacaoConexao.Status.ACEITA

        elif acao == 'recusar':

            solicitacao.status = SolicitacaoConexao.Status.RECUSADA

        else:
            raise ValidationError(
                'Ação inválida. Utilize aceitar ou recusar.'
            )

        solicitacao.save(
            update_fields=['status', 'atualizado_em']
        )

        return Response(
            {'mensagem': 'Solicitação respondida com sucesso.'},
            status=status.HTTP_200_OK
        )


# CANCELAR CONVITE PELO PSICÓLOGO

class ConvitePacienteCancelarView(APIView):

    permission_classes = [IsAuthenticated, IsPsicologo]

    @transaction.atomic
    def post(self, request, pk):

        convite = get_object_or_404(
            ConvitePaciente.objects.select_for_update(),
            pk=pk,
            psicologo=request.user.perfil_psicologo
        )

        if convite.status != ConvitePaciente.Status.PENDENTE:
            raise ValidationError(
                'Este convite não pode mais ser cancelado.'
            )

        convite.status = ConvitePaciente.Status.CANCELADO

        convite.save(
            update_fields=['status']
        )

        return Response(
            {'mensagem': 'Convite cancelado com sucesso.'},
            status=status.HTTP_200_OK
        )


# ENCERRAR VÍNCULO PELO PACIENTE

class EncerrarVinculoPacienteView(APIView):

    permission_classes = [IsAuthenticated, IsPaciente]

    @transaction.atomic
    def post(self, request):

        paciente = get_object_or_404(
            Paciente.objects.select_for_update(),
            user=request.user
        )

        vinculo = VinculoPaciente.objects.select_for_update().filter(
            paciente=paciente,
            status=VinculoPaciente.Status.ATIVO
        ).first()

        if vinculo is None or paciente.psicologo_id is None:
            raise ValidationError(
                'Você não possui um vínculo ativo para encerrar.'
            )

        if paciente.psicologo_id != vinculo.psicologo_id:
            raise ValidationError(
                'O vínculo atual está inconsistente. Entre em contato com o suporte.'
            )

        motivo = request.data.get('motivo', '')

        encerrar_vinculo(
            vinculo=vinculo,
            encerrado_por=VinculoPaciente.EncerradoPor.PACIENTE,
            motivo=motivo
        )

        return Response(
            {
                'mensagem': 'Vínculo encerrado com sucesso. '
                            'O psicólogo foi notificado.'
            },
            status=status.HTTP_200_OK
        )


# ENCERRAR VÍNCULO PELO PSICÓLOGO

class EncerrarVinculoPsicologoView(APIView):

    permission_classes = [IsAuthenticated, IsPsicologo]

    @transaction.atomic
    def post(self, request, paciente_id):

        psicologo = request.user.perfil_psicologo

        paciente = get_object_or_404(
            Paciente.objects.select_for_update(),
            pk=paciente_id,
            psicologo=psicologo
        )

        vinculo = VinculoPaciente.objects.select_for_update().filter(
            paciente=paciente,
            psicologo=psicologo,
            status=VinculoPaciente.Status.ATIVO
        ).first()

        if vinculo is None:
            raise ValidationError(
                'Não existe um vínculo ativo para este paciente.'
            )

        motivo = request.data.get('motivo', '')

        encerrar_vinculo(
            vinculo=vinculo,
            encerrado_por=VinculoPaciente.EncerradoPor.PSICOLOGO,
            motivo=motivo
        )

        return Response(
            {
                'mensagem': 'Vínculo encerrado com sucesso. '
                            'O paciente foi notificado.'
            },
            status=status.HTTP_200_OK
        )

#Parei aqui