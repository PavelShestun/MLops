{{/*
Общие фрагменты шаблонов. Вызов: {{ include "iris.fullname" . }}
Точка — текущий контекст: .Values, .Release, .Chart.
*/}}

{{/*
Базовое имя ресурсов: имя релиза; если в нём нет имени чарта — "<релиз>-iris".
Имена в Kubernetes — не длиннее 63 символов.
*/}}
{{- define "iris.fullname" -}}
{{- if contains .Chart.Name .Release.Name -}}
{{- .Release.Name | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- printf "%s-%s" .Release.Name .Chart.Name | trunc 63 | trimSuffix "-" -}}
{{- end -}}
{{- end -}}

{{/* Метки, по которым Service и Deployment находят свои Pod. Неизменны после установки. */}}
{{- define "iris.selectorLabels" -}}
app.kubernetes.io/name: {{ .Chart.Name }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}

{{/* Полный набор меток: + версия чарта и приложения, кто управляет ресурсом. */}}
{{- define "iris.labels" -}}
{{ include "iris.selectorLabels" . }}
helm.sh/chart: {{ printf "%s-%s" .Chart.Name .Chart.Version }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end -}}

{{/* Образ сервиса: тег из values или appVersion. */}}
{{- define "iris.image" -}}
{{- printf "%s:%s" .Values.image.repository (.Values.image.tag | default .Chart.AppVersion) -}}
{{- end -}}
