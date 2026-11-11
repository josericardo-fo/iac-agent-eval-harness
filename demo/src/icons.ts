// Mapeia o tipo Terraform para o ícone oficial da AWS (arquivos em public/icons).
export const iconFor = (type: string, id: string): string | null => {
  const name = id.split(".").slice(1).join(".");
  if (type === "aws_vpc") return "vpc";
  if (type === "aws_subnet")
    return name.includes("public") ? "subnet-public" : "subnet-private";
  if (type === "aws_internet_gateway" || type === "aws_nat_gateway")
    return "internet-gateway";
  if (type.startsWith("aws_route_table")) return "route-table";
  if (type.startsWith("aws_security_group")) return "security-group";
  if (type === "aws_instance") return "instance";
  if (type.startsWith("aws_db_")) return "rds";
  if (type === "aws_s3_object") return "s3-object";
  if (type.startsWith("aws_s3_bucket")) return "s3-bucket";
  if (type.startsWith("aws_dynamodb")) return "dynamodb";
  if (type.startsWith("aws_sqs")) return "sqs";
  if (type.startsWith("aws_lambda")) return "lambda";
  if (type.startsWith("aws_iam")) return "iam";
  return null;
};
