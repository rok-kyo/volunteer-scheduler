"""Forward chaining with fictional facts."""
from unittest import TestCase

from volunteer_scheduler.core.motor_regras import MotorRegras
from volunteer_scheduler.core.tipos import ErroEntrada


def padrao(predicado, **campos):
    return {'predicado': predicado, 'campos': campos}


def regra(id, quando, entao, prioridade=0):
    return {'id': id, 'prioridade': prioridade, 'fontes': ['teste_ficticio'],
            'quando': quando, 'entao': entao}


def afirmar(predicado, **campos):
    return {'tipo': 'afirmar', 'predicado': predicado, 'campos': campos}


def inicial(predicado, **campos):
    return {'predicado': predicado, 'campos': campos, 'fontes': ['entrada_ficticia']}


class MotorGenerico(TestCase):
    def test_encadeamento_de_tres_etapas_em_dominio_diferente(self):
        base = {'versao': 'teste', 'regras': [
            regra('R3', [padrao('alerta', pessoa='$pessoa')], [afirmar('avisar', pessoa='$pessoa')], 100),
            regra('R2', [padrao('risco', pessoa='$pessoa')], [afirmar('alerta', pessoa='$pessoa')]),
            regra('R1', [padrao('sensor', pessoa='$pessoa', alto=True)], [afirmar('risco', pessoa='$pessoa')])]}
        r = MotorRegras(base).executar('T', [inicial('sensor', pessoa='X', alto=True)])
        self.assertEqual([d.regra for d in r.disparos], ['R1', 'R2', 'R3'])
        self.assertEqual(r.rodadas, 3)
        self.assertTrue(any(f.predicado == 'avisar' for f in r.memoria))
        alerta = next(f for f in r.memoria if f.predicado == 'alerta')
        self.assertTrue(r.derivacoes[alerta.id])
        self.assertIn(alerta.id, r.disparos[-1].premissas)

    def test_juncao_nao_mistura_pessoas_e_nao_confunde_bool_com_inteiro(self):
        b = {'versao': 'teste', 'regras': [regra('R', [padrao('sensor', pessoa='$pessoa', alto=True),
             padrao('autorizado', pessoa='$pessoa')], [afirmar('alerta', pessoa='$pessoa')])]}
        r = MotorRegras(b).executar('T', [inicial('sensor', pessoa='X', alto=True),
             inicial('autorizado', pessoa='Y'), inicial('sensor', pessoa='Y', alto=1)])
        self.assertFalse(r.disparos)

    def test_refracao_e_ciclo_finito(self):
        b = {'versao': 'teste', 'regras': [
            regra('R1', [padrao('a', x='$x')], [afirmar('b', x='$x')]),
            regra('R2', [padrao('b', x='$x')], [afirmar('a', x='$x')])]}
        r = MotorRegras(b).executar('T', [inicial('a', x='X'), inicial('a', x='X')])
        self.assertEqual(len(r.memoria), 2)
        self.assertEqual(len(r.disparos), 2)

    def test_contradicao_nao_e_resolvida_silenciosamente_por_prioridade(self):
        acao = {'tipo': 'concluir', 'regra': 'RC', 'chave': '$pessoa', 'classe': 'custo',
                'pares': [['$pessoa', 'f']], 'valor': 0, 'motivo': 'teste'}
        b = {'versao': 'teste', 'regras': [
            regra('R1', [padrao('p', pessoa='$pessoa')], [acao], 100),
            regra('R2', [padrao('p', pessoa='$pessoa')], [dict(acao, valor=1)])]}
        with self.assertRaisesRegex(ErroEntrada, 'contraditórias'):
            MotorRegras(b).executar('T', [inicial('p', pessoa='X')])

    def test_alteracao_da_base_muda_conhecimento_sem_alterar_motor(self):
        acao = afirmar('resultado', valor=1)
        b = {'versao': 'teste', 'regras': [regra('R1', [padrao('a', presente=True)], [acao])]}
        antes = MotorRegras(b).executar('T', [inicial('a', presente=True)])
        acao['campos']['valor'] = 2
        depois = MotorRegras(b).executar('T', [inicial('a', presente=True)])
        self.assertNotEqual(antes.base_sha256, depois.base_sha256)
        self.assertEqual(next(f.campos['valor'] for f in depois.memoria if f.predicado == 'resultado'), 2)

    def test_limite_de_execucao(self):
        b = {'versao': 'teste', 'regras': [
            regra('R1', [padrao('a', x='$x')], [afirmar('b', x='$x')]),
            regra('R2', [padrao('b', x='$x')], [afirmar('c', x='$x')])]}
        with self.assertRaisesRegex(ErroEntrada, 'disparos'):
            MotorRegras(b, max_disparos=1).executar('T', [inicial('a', x='X')])

    def test_base_invalida_e_modelos_sem_eval(self):
        for acao in (afirmar('b', x='$inexistente'), afirmar('b', x='{x.__class__}')):
            with self.assertRaises(ErroEntrada):
                MotorRegras({'versao': 'teste', 'regras': [regra('R', [padrao('a', x='$x')], [acao])]})
