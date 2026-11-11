// Rótulo em português do tipo Terraform; o fallback é o tipo sem `aws_`.
const LABELS: [string, string][] = [
  ["aws_vpc", "VPC"],
  ["aws_internet_gateway", "gateway de internet"],
  ["aws_nat_gateway", "gateway NAT"],
  ["aws_subnet", "sub-rede"],
  ["aws_route_table_association", "associação de rota"],
  ["aws_route_table", "tabela de rotas"],
  ["aws_security_group", "grupo de segurança"],
  ["aws_instance", "servidor (EC2)"],
  ["aws_db_subnet_group", "sub-redes do banco"],
  ["aws_db_instance", "banco (RDS)"],
  ["aws_s3_object", "objeto S3"],
  ["aws_s3_bucket", "bucket S3"],
  ["aws_sqs", "fila SQS"],
  ["aws_dynamodb", "tabela DynamoDB"],
  ["aws_lambda", "função Lambda"],
  ["aws_iam", "IAM"],
];

export const typeLabel = (type: string): string =>
  LABELS.find(([prefix]) => type === prefix || type.startsWith(prefix))?.[1] ??
  type.replace(/^aws_/, "");
