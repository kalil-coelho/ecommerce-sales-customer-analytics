"""Exceções de domínio com mensagens acionáveis."""


class EcommerceAnalyticsError(RuntimeError):
    """Erro base do projeto."""


class InputFileError(EcommerceAnalyticsError):
    """Arquivo ausente ou formato não suportado."""


class SchemaValidationError(EcommerceAnalyticsError):
    """Schema ou coluna obrigatória inválida."""


class DataConversionError(EcommerceAnalyticsError):
    """Valor não pôde ser convertido com segurança."""


class CriticalQualityError(EcommerceAnalyticsError):
    """Falha crítica de qualidade que impede uso analítico."""


class DatabaseError(EcommerceAnalyticsError):
    """Falha de leitura ou escrita no banco analítico."""


class NoDataError(EcommerceAnalyticsError):
    """A etapa não possui dados suficientes."""


class ExportError(EcommerceAnalyticsError):
    """Falha ao gerar um artefato de exportação."""


class PipelineStageError(EcommerceAnalyticsError):
    """Etapa obrigatória do pipeline ficou incompleta."""
