# 2. Atributos de qualidade

Priorizam-se segurança, manutenibilidade e eficiência de desempenho, respectivamente, pelo tratamento de dados pessoais, pela evolução do projeto e pelo custo do processamento de currículos. A denominação “eficiência de desempenho” segue o enunciado; a referência bibliográfica do livro ainda precisa ser identificada pela equipe.

## Segurança

Currículos e perfis contêm dados pessoais. A configuração de sessão inclui:

```python
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',
    SESSION_COOKIE_SECURE=os.getenv('SESSION_COOKIE_SECURE', 'false').lower() == 'true',
```

[Configuração de sessão (L26-L28)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/bcd666570bfd9991b831b4f987cfff32f6d1aa53/app/__init__.py#L26-L28) mostra os atributos do cookie; `Secure` depende de configuração. **Cenário:** em implantação HTTPS configurada, inspecionar o cookie de sessão e verificar os três atributos. O código os configura; implantação, acesso de outros usuários e políticas RLS reais ainda exigem validação integrada. Testes com Supabase simulado não comprovam RLS real. O [ADR-0002](../adrs/0002-persistencia.md) registra a separação da atualização de perfil, não uma decisão sobre segurança de sessão ou RLS; falta ADR específico para esses mecanismos.

## Manutenibilidade

A evolução de políticas e integrações torna importante limitar o impacto de mudanças. O [ADR-0002](../adrs/0002-persistencia.md) registra a separação da persistência do perfil. A operação recebe contratos específicos:

```python
def update_profile_account(
    auth_writer: ProfileAuthWriter,
    profile_store: ProfilePersistence,
```

[Fluxo de perfil (L421-L423)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/490ce9c17953e2bee409024fc2ea23fc049c9fa2/app/routes.py#L421-L423) demonstra essa dependência. **Cenário:** substituir o adaptador por um duplo em teste e atualizar um perfil; verificar as chamadas e os dados resultantes nos casos de [teste de perfil](../tests/test_web_filters.py). Os contratos estão implementados; facilidade de mudanças futuras e integração real não são medidas por esse teste.

## Eficiência de desempenho

Análises de linguagem podem consumir recursos e tempo. O [ADR-0001](../adrs/0001-estrutura-geral.md) mantém uma aplicação principal e considera avaliar processamento assíncrono se medições justificarem; não registra cache como decisão específica. A fachada usa um lock:

```python
        with self._lock:
            with stage("input_extraction"):
```

[Fachada (L62-L63)](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/bcd666570bfd9991b831b4f987cfff32f6d1aa53/src/matching/facade.py#L62-L63) demonstra a região coordenada; [configuração do lock](https://github.com/Makezuko/SI-PI6-2026-T101-G04/blob/bcd666570bfd9991b831b4f987cfff32f6d1aa53/app/analysis.py#L79-L87) o injeta. **Cenário:** enviar análises simultâneas em ambiente de teste controlado, registrar tempos e verificar a espera pela região protegida. O processamento síncrono simplifica a operação, mas pode limitar concorrência e aumentar o tempo de resposta; o lock não isola falhas. Não há meta ou medição de carga comprovada aqui. Fila e processamento assíncrono são propostas, não implementação atual.
