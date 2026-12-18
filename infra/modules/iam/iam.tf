data "aws_caller_identity" "current" {}

resource "aws_iam_policy" "document_upload" {
  name = "getsmart-${var.environment}-document-upload"

  description = "Allow uploads to GETSMART documents"

  policy = jsonencode({
    Version = "2012-10-17"

    Statement = [
      {
        Sid    = "AllowDocumentUpload"
        Effect = "Allow"

        Action = [
          "s3:PutObject"
        ]

        Resource = [
          "${var.bucket_arn}/users/*/documents/*"
        ]
      }
    ]
  })
}

#To fix and specify name
resource "aws_iam_policy" "bedrock-invokeModel" {
  name        = "getsmart-${var.environment}-bedrock-invokeModel"
  path        = "/"
  description = "Policy for getsmart to call bedrock invokeModel"

  policy = jsonencode({
    "Version" : "2012-10-17",
    "Statement" : [
      {
        "Sid" : "Statement1",
        "Effect" : "Allow",
        "Action" : [
          "bedrock:InvokeModel",
        ],
        "Resource" : [
          "arn:aws:bedrock:us-east-1:${data.aws_caller_identity.current.account_id}:inference-profile/us.amazon.nova-2-lite-v1:0",
          "arn:aws:bedrock:us-east-1::foundation-model/amazon.nova-2-lite-v1:0",
          "arn:aws:bedrock:us-east-2::foundation-model/amazon.nova-2-lite-v1:0",
          "arn:aws:bedrock:us-west-2::foundation-model/amazon.nova-2-lite-v1:0",
        ]
      },
      {
        "Sid" : "Statement4",
        "Effect" : "Allow",
        "Action" : [
          "bedrock:GetInferenceProfile"
        ],
        "Resource" : [
          "arn:aws:bedrock:us-east-1:${data.aws_caller_identity.current.account_id}:inference-profile/us.amazon.nova-2-lite-v1:0",
        ]
      },
      {
        "Sid" : "Statement6",
        "Effect" : "Allow",
        "Action" : [
          "bedrock:InvokeModelWithResponseStream",
        ],
        "Resource" : [
          "arn:aws:bedrock:us-east-1:${data.aws_caller_identity.current.account_id}:inference-profile/us.amazon.nova-2-lite-v1:0",
          "arn:aws:bedrock:us-east-1::foundation-model/amazon.nova-2-lite-v1:0",
          "arn:aws:bedrock:us-east-2::foundation-model/amazon.nova-2-lite-v1:0",
          "arn:aws:bedrock:us-west-2::foundation-model/amazon.nova-2-lite-v1:0",
        ]
      },
    ]
  })
}


resource "aws_iam_role" "django-api" {
  name = "getsmart-${var.environment}-django-api"

  assume_role_policy = jsonencode({
    "Version" : "2012-10-17",
    "Statement" = [{
      Effect = "Allow"
      Action = "sts:AssumeRole"
      Principal = {
        AWS = "arn:aws:iam::${data.aws_caller_identity.current.account_id}:user/dev"
      }
    }]
  })
}

resource "aws_iam_role_policy_attachment" "django-api_bedrock" {
  role       = aws_iam_role.django-api.name
  policy_arn = aws_iam_policy.bedrock-invokeModel.arn
}


