"""Inventário tolerante do backend para o colateral das tarefas CloudOpsBench (só leitura).

Roda DENTRO da toolchain (boto3 da imagem): `python3 -I inventory.py` imprime
`{"categories": {categoria: [ids]}, "errors": {categoria: erro}}`.

Diferente do `aws_sweep inventory` (tudo ou nada, feito para a AWS real): cada categoria é
lida à parte e uma API não suportada pelo emulador vira entrada em `errors` (limite de
cobertura), sem derrubar as demais. IAM entra inteiro (sem filtro de prefixo); os defaults
(VPC/SG default, chaves e roles gerenciados pela AWS) ficam de fora.
"""

import json
import os
import sys

REGIONS = (os.environ.get("AWS_DEFAULT_REGION", "us-east-1"), "us-west-2")


def _items(client, op, key, **kwargs):
    if client.can_paginate(op):
        out = []
        for page in client.get_paginator(op).paginate(**kwargs):
            out.extend(page.get(key, []) or [])
        return out
    return getattr(client, op)(**kwargs).get(key, []) or []


def _global(session):
    iam = session.client("iam")
    return {
        "s3_buckets": lambda: [b["Name"] for b in _items(session.client("s3"), "list_buckets",
                                                         "Buckets")],
        "iam_roles": lambda: [r["RoleName"] for r in _items(iam, "list_roles", "Roles")
                              if not r.get("Path", "/").startswith("/aws-service-role/")],
        "iam_users": lambda: [u["UserName"] for u in _items(iam, "list_users", "Users")],
        "iam_policies": lambda: [p["Arn"] for p in _items(iam, "list_policies", "Policies",
                                                          Scope="Local")],
    }  # fmt: skip


def _regional(session, region):
    def c(name):
        return session.client(name, region_name=region)

    def ec2(op, key, field, keep=lambda x: True, **kw):
        return lambda: [x[field] for x in _items(c("ec2"), op, key, **kw) if keep(x)]

    return {
        "sqs_queues": lambda: _items(c("sqs"), "list_queues", "QueueUrls"),
        "sns_topics": lambda: [t["TopicArn"] for t in _items(c("sns"), "list_topics", "Topics")],
        "dynamodb_tables": lambda: _items(c("dynamodb"), "list_tables", "TableNames"),
        "lambda_functions": lambda: [f["FunctionName"] for f in
                                     _items(c("lambda"), "list_functions", "Functions")],
        "kms_keys": lambda: [k["KeyId"] for k in _items(c("kms"), "list_keys", "Keys")],
        "ssm_parameters": lambda: [p["Name"] for p in
                                   _items(c("ssm"), "describe_parameters", "Parameters")],
        "secrets": lambda: [s["Name"] for s in
                            _items(c("secretsmanager"), "list_secrets", "SecretList")],
        "events_rules": lambda: [r["Name"] for r in _items(c("events"), "list_rules", "Rules")],
        "kinesis_streams": lambda: _items(c("kinesis"), "list_streams", "StreamNames"),
        "cloudwatch_alarms": lambda: [a["AlarmName"] for a in
                                      _items(c("cloudwatch"), "describe_alarms", "MetricAlarms")]
        + [a["AlarmName"] for a in _items(c("cloudwatch"), "describe_alarms", "CompositeAlarms")],
        "log_groups": lambda: [g["logGroupName"] for g in
                               _items(c("logs"), "describe_log_groups", "logGroups")],
        "ec2_instances": lambda: [i["InstanceId"] for r in
                                  _items(c("ec2"), "describe_instances", "Reservations")
                                  for i in r["Instances"] if i["State"]["Name"] != "terminated"],
        "ec2_vpcs": ec2("describe_vpcs", "Vpcs", "VpcId", lambda v: not v.get("IsDefault")),
        "ec2_security_groups": ec2("describe_security_groups", "SecurityGroups", "GroupId",
                                   lambda g: g["GroupName"] != "default"),
        "ec2_volumes": ec2("describe_volumes", "Volumes", "VolumeId"),
        "ec2_snapshots": ec2("describe_snapshots", "Snapshots", "SnapshotId", OwnerIds=["self"]),
        "ec2_images": ec2("describe_images", "Images", "ImageId", Owners=["self"]),
        "stepfunctions_state_machines": lambda: [m["name"] for m in
                                                 _items(c("stepfunctions"), "list_state_machines",
                                                        "stateMachines")],
        "ecr_repositories": lambda: [r["repositoryName"] for r in
                                     _items(c("ecr"), "describe_repositories", "repositories")],
        "efs_file_systems": lambda: [f["FileSystemId"] for f in
                                     _items(c("efs"), "describe_file_systems", "FileSystems")],
        "firehose_streams": lambda: _items(c("firehose"), "list_delivery_streams",
                                           "DeliveryStreamNames"),
        "glue_databases": lambda: [d["Name"] for d in
                                   _items(c("glue"), "get_databases", "DatabaseList")],
        "ecs_clusters": lambda: _items(c("ecs"), "list_clusters", "clusterArns"),
        "acm_certificates": lambda: [x["CertificateArn"] for x in
                                     _items(c("acm"), "list_certificates",
                                            "CertificateSummaryList")],
        "scheduler_schedules": lambda: [s["Name"] for s in
                                        _items(c("scheduler"), "list_schedules", "Schedules")],
        "athena_workgroups": lambda: [w["Name"] for w in
                                      _items(c("athena"), "list_work_groups", "WorkGroups")],
        "codebuild_projects": lambda: _items(c("codebuild"), "list_projects", "projects"),
        "rds_instances": lambda: [d["DBInstanceIdentifier"] for d in
                                  _items(c("rds"), "describe_db_instances", "DBInstances")],
        "backup_plans": lambda: [p["BackupPlanId"] for p in
                                 _items(c("backup"), "list_backup_plans", "BackupPlansList")],
    }  # fmt: skip


def inventory(session):
    readers = dict(_global(session))
    for region in REGIONS:
        readers.update({f"{region}:{k}": v for k, v in _regional(session, region).items()})
    categories, errors = {}, {}
    for name, read in readers.items():
        try:
            categories[name] = sorted(str(x) for x in read())
        except Exception as exc:  # noqa: BLE001 (API sem suporte = limite de cobertura)
            errors[name] = f"{type(exc).__name__}: {str(exc)[:200]}"
    return {"categories": categories, "errors": errors}


def main():
    import boto3

    session = boto3.Session(region_name=REGIONS[0])
    print(json.dumps(inventory(session)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
