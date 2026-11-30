
from django.db import transaction
from django.shortcuts import get_object_or_404

from rest_framework import status
from rest_framework.generics import CreateAPIView, ListAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import BasePermission
from rest_framework.exceptions import ValidationError

from .models import (
    Psicologo,
    Paciente,
    ConvitePaciente,
    SolicitacaoConexao
)

from .serializers import (
    PsicologoSerializer,
    PacienteSerializer,
    ConvitePacienteSerializer,
    FinalizarCadastroPacienteSerializer,
    SolicitacaoConexaoSerializer
)


# PERMISSÕES

class IsPsicologo(BasePermission):

    def has_permission(self, request, view):
        return hasattr(request.user, 'perfil_psicologo')


class IsPaciente(BasePermission):

    def has_permission(self, request, view):
        return hasattr(request.user, 'perfil_paciente')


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
            SolicitacaoConexao,
            pk=pk,
            psicologo=request.user.perfil_psicologo
        )

        if solicitacao.status != SolicitacaoConexao.Status.PENDENTE:
            raise ValidationError(
                'Esta solicitação já foi respondida.'
            )

        acao = request.data.get('acao')

        if acao == 'aceitar':

            paciente = solicitacao.paciente

            if paciente.psicologo_id is not None:
                raise ValidationError(
                    'Este paciente já possui um psicólogo vinculado.'
                )

            paciente.psicologo = solicitacao.psicologo
            paciente.save(update_fields=['psicologo'])

            solicitacao.status = SolicitacaoConexao.Status.ACEITA

        elif acao == 'recusar':

            solicitacao.status = SolicitacaoConexao.Status.RECUSADA

        else:
            raise ValidationError(
                'Ação inválida. Utilize aceitar ou recusar.'
            )

        solicitacao.save(update_fields=['status', 'atualizado_em'])

        return Response(
            {'mensagem': 'Solicitação respondida com sucesso.'},
            status=status.HTTP_200_OK
        )
