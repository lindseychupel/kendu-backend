
from django.urls import path

from .views import (
    PsicologoCreateView,
    PacienteCreateView,
    ConvitePacienteCreateView,
    FinalizarCadastroPacienteView,
    ConvitePacienteCancelarView,
    SolicitacaoConexaoCreateView,
    SolicitacaoConexaoListView,
    SolicitacaoConexaoResponderView,
    EncerrarVinculoPacienteView,
    EncerrarVinculoPsicologoView,
)

urlpatterns = [

    # Cadastro
    path('psicologos/cadastro/', PsicologoCreateView.as_view()),
    path('pacientes/cadastro/', PacienteCreateView.as_view()),

    # Convites
    path('convites/', ConvitePacienteCreateView.as_view()),
    path('convites/finalizar/', FinalizarCadastroPacienteView.as_view()),
    path(
        'convites/<int:pk>/cancelar/',
        ConvitePacienteCancelarView.as_view()
    ),

    # Solicitações de conexão
    path('solicitacoes/', SolicitacaoConexaoCreateView.as_view()),
    path('solicitacoes/recebidas/', SolicitacaoConexaoListView.as_view()),
    path(
        'solicitacoes/<int:pk>/responder/',
        SolicitacaoConexaoResponderView.as_view()
    ),

    # Encerramento de vínculos
    path(
        'pacientes/vinculo/encerrar/',
        EncerrarVinculoPacienteView.as_view()
    ),
    path(
        'psicologos/pacientes/<int:paciente_id>/encerrar-vinculo/',
        EncerrarVinculoPsicologoView.as_view()
    ),

]
