resource "aws_apigatewayv2_api" "api" {
  name          = local.workspace
  protocol_type = "HTTP"

  tags = {
    Name = local.workspace
  }
}

resource "aws_apigatewayv2_stage" "api" {
  api_id      = aws_apigatewayv2_api.api.id
  name        = "$default"
  auto_deploy = true
  access_log_settings {
    destination_arn = aws_cloudwatch_log_group.logs.arn
    format          = <<EOF
{"requestId": "$context.requestId", "ip": "$context.identity.sourceIp", "caller": "$context.identity.caller", "user":"$context.identity.user", "requestTime": "$context.requestTime", "httpMethod": "$context.httpMethod", "status": "$context.status", "protocol": "$context.protocol", "responseLength": "$context.responseLength", "error": "$context.error.message", "user-agent": "$context.identity.userAgent", "integration_error": "$context.integration.error" }
EOF
  }

  tags = {
    Name = local.workspace
  }
}

resource "aws_apigatewayv2_route" "api" {
  api_id    = aws_apigatewayv2_api.api.id
  route_key = "$default"
  target    = "integrations/${aws_apigatewayv2_integration.api.id}"
}

resource "aws_apigatewayv2_integration" "api" {
  api_id           = aws_apigatewayv2_api.api.id
  integration_type = "AWS_PROXY"

  connection_type        = "INTERNET"
  integration_method     = "ANY"
  integration_uri        = aws_lambda_function.api.arn
  payload_format_version = "2.0"
}

