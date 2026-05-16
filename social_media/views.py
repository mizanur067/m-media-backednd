from django.shortcuts import render
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from django.contrib.auth.hashers import make_password, check_password
from django.conf import settings
from .models import user_details as UserDetails , audio_file 

import boto3
import uuid
from django.db.models import Q

@api_view(['POST'])
def register_user(request):
    username=request.data.get("username")
    email=request.data.get("email")
    if UserDetails.objects.filter(Q(username=username) | Q(email=email)).exists():
        return Response(
            {"message": "Username or email already exists",'status':'error'},
            status=status.HTTP_400_BAD_REQUEST
        )

    image_url = None

    profile_picture = request.FILES.get("profile_picture")

    # Upload directly to AWS S3
    if profile_picture:

        s3 = boto3.client(
            "s3",
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
            region_name=settings.AWS_S3_REGION_NAME
        )

        file_name = f"profile_pictures/{uuid.uuid4()}_{profile_picture.name}"

        s3.upload_fileobj(
            profile_picture,
            settings.AWS_STORAGE_BUCKET_NAME,
            file_name,
            ExtraArgs={
                "ContentType": profile_picture.content_type
            }
        )

        image_url = f"{file_name}"

    # Store only image URL in DB
    user = UserDetails.objects.create(
        name=request.data.get("name"),
        username=request.data.get("username"),
        email=request.data.get("email"),
        password=make_password(request.data.get("password")),
        address=request.data.get("address"),
        phone_number=request.data.get("phone_number"),
        PIN=request.data.get("PIN"),
        country=request.data.get("country"),
        city=request.data.get("city"),
        profile_picture=image_url
    )

    return Response({
        "message": "User registered successfully",
        "profile_picture": image_url,
        'status': 'success'
    }, status=status.HTTP_201_CREATED)


@api_view(["POST"])
def get_user(request):

    username = request.data.get("username")
    email = request.data.get("email")

    if not username and not email:
        return Response(
            {"message": "username or email required",'status':'error'},
            status=status.HTTP_400_BAD_REQUEST
        )

    try:

        user = UserDetails.objects.get(
            Q(username=username) | Q(email=email)
        )

        image_url = None

        if user.profile_picture:

            s3 = boto3.client(
                "s3",
                aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
                aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
                region_name=settings.AWS_S3_REGION_NAME
            )

            image_url = s3.generate_presigned_url(
                "get_object",
                Params={
                    "Bucket": settings.AWS_STORAGE_BUCKET_NAME,
                    "Key": user.profile_picture
                },
                ExpiresIn=3600
            )

        return Response({   'data':{

            "id": user.id,
            "name": user.name,
            "username": user.username,
            "email": user.email,
            "address": user.address,
            "phone_number": user.phone_number,
            "PIN": user.PIN,
            "country": user.country,
            "city": user.city,
            "profile_picture": image_url

        }, 'status': 'success'}, status=status.HTTP_200_OK)

    except UserDetails.DoesNotExist:

        return Response(
            {"message": "User not found",'status':'error'},
            status=status.HTTP_404_NOT_FOUND
        )
    


@api_view(["POST"])
def login_user(request):
    username = request.data.get("username")
    email=username
    password = request.data.get("password")

    
    try:

        user = UserDetails.objects.get(
            Q(username=username) | Q(email=email)
        )

        if not check_password(password, user.password):
            return Response(
                {"message": "Invalid credentials",'status':'error'},
                status=status.HTTP_401_UNAUTHORIZED
            )

        return Response({
            "message": "Login successful",
            'status': 'success'
        }, status=status.HTTP_200_OK)
    except UserDetails.DoesNotExist:

        return Response(
            {"message": "User not found",'status':'error'},
            status=status.HTTP_404_NOT_FOUND
        )
    

@api_view(['POST'])
def upload_audio(request):

    try:

        title = request.data.get("title")
        description = request.data.get("description")
        uploaded_by = request.data.get("uploaded_by")
        is_public = request.data.get("is_public")

        audio = request.FILES.get("audio")
        image = request.FILES.get("frontpage_image")

        if not audio:
            return Response(
                {"message": "Audio file required",'status':'error'},
                status=status.HTTP_400_BAD_REQUEST
            )

        s3 = boto3.client(
            's3',
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
            region_name=settings.AWS_S3_REGION_NAME
        )

        # AUDIO UPLOAD
        audio_extension = audio.name.split('.')[-1]

        audio_key = f"audio/{uuid.uuid4()}.{audio_extension}"

        s3.upload_fileobj(
            audio,
            settings.AWS_STORAGE_BUCKET_NAME,
            audio_key,
            ExtraArgs={
                "ContentType": audio.content_type
            }
        )

        # IMAGE UPLOAD
        image_key = None

        if image:

            image_extension = image.name.split('.')[-1]

            image_key = f"images/{uuid.uuid4()}.{image_extension}"

            s3.upload_fileobj(
                image,
                settings.AWS_STORAGE_BUCKET_NAME,
                image_key,
                ExtraArgs={
                    "ContentType": image.content_type
                }
            )

        # SAVE TO DATABASE
        new_audio = audio_file.objects.create(
            title=title,
            description=description,
            audio_file=audio_key,
            uploaded_by=uploaded_by,
            frontpage_image=image_key,
            is_public=is_public == "true"
        )

        return Response({"data":{
            "message": "Audio uploaded successfully",
            "id": new_audio.id,
            "audio_key": audio_key,
            "image_key": image_key
        },"status":"success"})

    except Exception as e:

        print(e)

        return Response(
            {"message": "Upload failed", "status": "error"  },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )