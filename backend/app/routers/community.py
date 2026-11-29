"""Social community hub: posts, comments, likes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user, get_optional_user
from app.models import Comment, Post, PostLike, User
from app.schemas import CommentCreate, PostCreate, PostOut

router = APIRouter(prefix="/api/community", tags=["community"])


def _out(post: Post, user: User | None, liked_ids: set[int] | None = None) -> PostOut:
    out = PostOut.model_validate(post)
    if user is not None:
        if liked_ids is not None:
            out.liked_by_me = post.id in liked_ids
        else:
            out.liked_by_me = any(l.user_id == user.id for l in post.like_rows)
    return out


def _get_post(db: Session, post_id: int) -> Post:
    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    return post


@router.get("/posts", response_model=list[PostOut])
def list_posts(
    topic: str | None = None,
    db: Session = Depends(get_db),
    current: User | None = Depends(get_optional_user),
):
    q = db.query(Post)
    if topic:
        q = q.filter(Post.topic == topic)
    posts = q.order_by(Post.created_at.desc()).limit(100).all()
    liked: set[int] = set()
    if current is not None and posts:
        liked = {
            pid
            for (pid,) in db.query(PostLike.post_id).filter(
                PostLike.user_id == current.id,
                PostLike.post_id.in_([p.id for p in posts]),
            )
        }
    return [_out(p, current, liked) for p in posts]


@router.post("/posts", response_model=PostOut, status_code=201)
def create_post(
    payload: PostCreate,
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not payload.title.strip() or not payload.body.strip():
        raise HTTPException(status_code=422, detail="Title and body are required")
    post = Post(
        author_id=current.id,
        author_name=current.full_name,
        author_role=current.role,
        **payload.model_dump(),
    )
    db.add(post)
    db.commit()
    db.refresh(post)
    return _out(post, current)


@router.get("/posts/{post_id}", response_model=PostOut)
def get_post(
    post_id: int,
    db: Session = Depends(get_db),
    current: User | None = Depends(get_optional_user),
):
    return _out(_get_post(db, post_id), current)


@router.delete("/posts/{post_id}", status_code=204)
def delete_post(
    post_id: int,
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    post = _get_post(db, post_id)
    if post.author_id != current.id:
        raise HTTPException(status_code=403, detail="Not your post")
    db.delete(post)
    db.commit()


@router.post("/posts/{post_id}/comments", response_model=PostOut, status_code=201)
def add_comment(
    post_id: int,
    payload: CommentCreate,
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    post = _get_post(db, post_id)
    if not payload.body.strip():
        raise HTTPException(status_code=422, detail="Comment cannot be empty")
    comment = Comment(
        post_id=post_id,
        author_id=current.id,
        author_name=current.full_name,
        author_role=current.role,
        body=payload.body.strip(),
    )
    db.add(comment)
    db.commit()
    db.refresh(post)
    return _out(post, current)


@router.post("/posts/{post_id}/like", response_model=PostOut)
def like_post(
    post_id: int,
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Toggle the current user's like (one like per user per post)."""
    post = _get_post(db, post_id)
    existing = (
        db.query(PostLike)
        .filter(PostLike.post_id == post_id, PostLike.user_id == current.id)
        .first()
    )
    if existing:
        db.delete(existing)
        post.likes = max(0, (post.likes or 0) - 1)
    else:
        db.add(PostLike(post_id=post_id, user_id=current.id))
        post.likes = (post.likes or 0) + 1
    db.commit()
    db.refresh(post)
    return _out(post, current)
