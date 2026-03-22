"""
Collaborative Workspace Management for Team Code Generation.

Provides shared workspaces, code sharing, review workflows, and team analytics.
"""

import json
import time
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..utils.logger import setup_logger

logger = setup_logger(__name__)


@dataclass
class TeamMember:
    """Represents a team member in the workspace."""

    user_id: str
    username: str
    role: str  # 'admin', 'developer', 'reviewer'
    joined_at: float
    last_active: float
    permissions: List[str]


@dataclass
class SharedCode:
    """Represents a shared code snippet or project."""

    code_id: str
    title: str
    description: str
    python_code: str
    target_languages: List[str]
    created_by: str
    created_at: float
    updated_at: float
    tags: List[str]
    is_public: bool
    collaborators: List[str]
    reviews: List[Dict[str, Any]]
    versions: List[Dict[str, Any]]


@dataclass
class CodeReview:
    """Represents a code review session."""

    review_id: str
    code_id: str
    reviewer_id: str
    status: str  # 'pending', 'approved', 'rejected', 'changes_requested'
    comments: List[Dict[str, Any]]
    created_at: float
    completed_at: Optional[float]


@dataclass
class Workspace:
    """Represents a collaborative workspace."""

    workspace_id: str
    name: str
    description: str
    created_by: str
    created_at: float
    members: List[TeamMember]
    shared_codes: List[SharedCode]
    reviews: List[CodeReview]
    settings: Dict[str, Any]


class CollaborativeWorkspaceManager:
    """Manages collaborative workspaces and team features."""

    def __init__(self, workspace_dir: str = "workspaces"):
        """
        Initialize the collaborative workspace manager.

        Args:
            workspace_dir: Directory to store workspace data
        """
        self.workspace_dir = Path(workspace_dir)
        self.workspace_dir.mkdir(parents=True, exist_ok=True)
        self.workspaces: Dict[str, Workspace] = {}
        self.current_workspace: Optional[Workspace] = None

        self._load_workspaces()
        logger.info(
            f"Collaborative workspace manager initialized with {len(self.workspaces)} workspaces"
        )

    def _load_workspaces(self) -> None:
        """Load workspaces from disk."""
        for workspace_file in self.workspace_dir.glob("*.json"):
            try:
                with open(workspace_file, "r") as f:
                    data = json.load(f)

                # Reconstruct workspace objects
                members = [TeamMember(**member) for member in data["members"]]
                shared_codes = [SharedCode(**code) for code in data["shared_codes"]]
                reviews = [CodeReview(**review) for review in data["reviews"]]

                workspace = Workspace(
                    workspace_id=data["workspace_id"],
                    name=data["name"],
                    description=data["description"],
                    created_by=data["created_by"],
                    created_at=data["created_at"],
                    members=members,
                    shared_codes=shared_codes,
                    reviews=reviews,
                    settings=data["settings"],
                )

                self.workspaces[workspace.workspace_id] = workspace

            except Exception as e:
                logger.error(f"Failed to load workspace {workspace_file}: {e}")

    def _save_workspace(self, workspace: Workspace) -> None:
        """Save workspace to disk."""
        try:
            workspace_file = self.workspace_dir / f"{workspace.workspace_id}.json"

            with open(workspace_file, "w") as f:
                json.dump(asdict(workspace), f, indent=2)

        except Exception as e:
            logger.error(f"Failed to save workspace {workspace.workspace_id}: {e}")

    def create_workspace(self, name: str, description: str, created_by: str) -> str:
        """
        Create a new collaborative workspace.

        Args:
            name: Workspace name
            description: Workspace description
            created_by: User ID of creator

        Returns:
            Workspace ID
        """
        workspace_id = str(uuid.uuid4())

        # Create admin member
        admin = TeamMember(
            user_id=created_by,
            username=created_by,  # TODO: Get actual username
            role="admin",
            joined_at=time.time(),
            last_active=time.time(),
            permissions=["create", "read", "update", "delete", "invite", "manage"],
        )

        workspace = Workspace(
            workspace_id=workspace_id,
            name=name,
            description=description,
            created_by=created_by,
            created_at=time.time(),
            members=[admin],
            shared_codes=[],
            reviews=[],
            settings={
                "allow_public_sharing": True,
                "require_reviews": False,
                "auto_save": True,
                "notification_settings": {
                    "email_notifications": True,
                    "review_requests": True,
                    "workspace_updates": True,
                },
            },
        )

        self.workspaces[workspace_id] = workspace
        self._save_workspace(workspace)

        logger.info(f"Created workspace '{name}' ({workspace_id}) by {created_by}")
        return workspace_id

    def join_workspace(
        self, workspace_id: str, user_id: str, username: str, role: str = "developer"
    ) -> bool:
        """
        Add a user to a workspace.

        Args:
            workspace_id: Workspace ID
            user_id: User ID
            username: Username
            role: User role

        Returns:
            Success status
        """
        if workspace_id not in self.workspaces:
            return False

        workspace = self.workspaces[workspace_id]

        # Check if user is already a member
        for member in workspace.members:
            if member.user_id == user_id:
                return False

        # Determine permissions based on role
        permissions = {
            "admin": ["create", "read", "update", "delete", "invite", "manage"],
            "developer": ["create", "read", "update", "share"],
            "reviewer": ["read", "review", "comment"],
        }.get(role, ["read"])

        new_member = TeamMember(
            user_id=user_id,
            username=username,
            role=role,
            joined_at=time.time(),
            last_active=time.time(),
            permissions=permissions,
        )

        workspace.members.append(new_member)
        self._save_workspace(workspace)

        logger.info(f"User {username} joined workspace '{workspace.name}' as {role}")
        return True

    def share_code(
        self,
        workspace_id: str,
        user_id: str,
        title: str,
        description: str,
        python_code: str,
        target_languages: List[str],
        tags: Optional[List[str]] = None,
        is_public: bool = False,
    ) -> Optional[str]:
        """
        Share code in a workspace.

        Args:
            workspace_id: Workspace ID
            user_id: User who is sharing
            title: Code title
            description: Code description
            python_code: Python source code
            target_languages: List of target languages
            tags: Code tags
            is_public: Whether code is publicly visible

        Returns:
            Code ID if successful
        """
        if workspace_id not in self.workspaces:
            return None

        workspace = self.workspaces[workspace_id]

        # Check if user has permission
        user_permissions = []
        for member in workspace.members:
            if member.user_id == user_id:
                user_permissions = member.permissions
                break

        if "create" not in user_permissions and "share" not in user_permissions:
            return None

        code_id = str(uuid.uuid4())

        shared_code = SharedCode(
            code_id=code_id,
            title=title,
            description=description,
            python_code=python_code,
            target_languages=target_languages,
            created_by=user_id,
            created_at=time.time(),
            updated_at=time.time(),
            tags=tags or [],
            is_public=is_public,
            collaborators=[user_id],
            reviews=[],
            versions=[
                {
                    "version": 1,
                    "timestamp": time.time(),
                    "code": python_code,
                    "changes": "Initial version",
                }
            ],
        )

        workspace.shared_codes.append(shared_code)
        self._save_workspace(workspace)

        logger.info(f"Code '{title}' shared in workspace '{workspace.name}' by {user_id}")
        return code_id

    def request_review(
        self,
        workspace_id: str,
        code_id: str,
        requester_id: str,
        reviewer_ids: List[str],
        description: str = "",
    ) -> Optional[str]:
        """
        Request code review.

        Args:
            workspace_id: Workspace ID
            code_id: Code ID to review
            requester_id: User requesting review
            reviewer_ids: List of reviewer user IDs
            description: Review request description

        Returns:
            Review ID if successful
        """
        if workspace_id not in self.workspaces:
            return None

        workspace = self.workspaces[workspace_id]

        # Find the code
        code = None
        for shared_code in workspace.shared_codes:
            if shared_code.code_id == code_id:
                code = shared_code
                break

        if not code:
            return None

        review_id = str(uuid.uuid4())

        for reviewer_id in reviewer_ids:
            review = CodeReview(
                review_id=f"{review_id}_{reviewer_id}",
                code_id=code_id,
                reviewer_id=reviewer_id,
                status="pending",
                comments=[
                    {
                        "user_id": requester_id,
                        "comment": description,
                        "timestamp": time.time(),
                        "type": "request",
                    }
                ],
                created_at=time.time(),
                completed_at=None,
            )

            workspace.reviews.append(review)

        self._save_workspace(workspace)

        logger.info(f"Review requested for code '{code.title}' by {requester_id}")
        return review_id

    def submit_review(
        self, workspace_id: str, review_id: str, reviewer_id: str, status: str, comments: List[str]
    ) -> bool:
        """
        Submit a code review.

        Args:
            workspace_id: Workspace ID
            review_id: Review ID
            reviewer_id: Reviewer user ID
            status: Review status ('approved', 'rejected', 'changes_requested')
            comments: List of review comments

        Returns:
            Success status
        """
        if workspace_id not in self.workspaces:
            return False

        workspace = self.workspaces[workspace_id]

        # Find the review
        review = None
        for r in workspace.reviews:
            if r.review_id == review_id and r.reviewer_id == reviewer_id:
                review = r
                break

        if not review:
            return False

        review.status = status
        review.completed_at = time.time()

        # Add comments
        for comment in comments:
            review.comments.append(
                {
                    "user_id": reviewer_id,
                    "comment": comment,
                    "timestamp": time.time(),
                    "type": "review",
                }
            )

        self._save_workspace(workspace)

        logger.info(f"Review {review_id} submitted by {reviewer_id} with status '{status}'")
        return True

    def get_workspace_stats(self, workspace_id: str) -> Optional[Dict[str, Any]]:
        """
        Get workspace statistics.

        Args:
            workspace_id: Workspace ID

        Returns:
            Statistics dictionary
        """
        if workspace_id not in self.workspaces:
            return None

        workspace = self.workspaces[workspace_id]

        # Calculate statistics
        total_codes = len(workspace.shared_codes)
        total_reviews = len(workspace.reviews)
        active_members = len(
            [m for m in workspace.members if time.time() - m.last_active < 7 * 24 * 60 * 60]
        )  # Active in last 7 days

        approved_reviews = len([r for r in workspace.reviews if r.status == "approved"])
        pending_reviews = len([r for r in workspace.reviews if r.status == "pending"])

        # Language usage
        language_usage: Dict[str, int] = {}
        for code in workspace.shared_codes:
            for lang in code.target_languages:
                language_usage[lang] = language_usage.get(lang, 0) + 1

        return {
            "workspace_name": workspace.name,
            "total_members": len(workspace.members),
            "active_members": active_members,
            "total_codes": total_codes,
            "total_reviews": total_reviews,
            "approved_reviews": approved_reviews,
            "pending_reviews": pending_reviews,
            "review_completion_rate": approved_reviews / max(total_reviews, 1),
            "language_usage": language_usage,
            "created_at": workspace.created_at,
            "days_old": (time.time() - workspace.created_at) / (24 * 60 * 60),
        }

    def get_user_workspaces(self, user_id: str) -> List[Dict[str, Any]]:
        """
        Get all workspaces for a user.

        Args:
            user_id: User ID

        Returns:
            List of workspace summaries
        """
        user_workspaces = []

        for workspace in self.workspaces.values():
            # Check if user is a member
            for member in workspace.members:
                if member.user_id == user_id:
                    user_workspaces.append(
                        {
                            "workspace_id": workspace.workspace_id,
                            "name": workspace.name,
                            "description": workspace.description,
                            "role": member.role,
                            "joined_at": member.joined_at,
                            "member_count": len(workspace.members),
                            "code_count": len(workspace.shared_codes),
                        }
                    )
                    break

        return user_workspaces

    def search_shared_code(
        self,
        workspace_id: str,
        query: str,
        tags: Optional[List[str]] = None,
        languages: Optional[List[str]] = None,
    ) -> List[SharedCode]:
        """
        Search shared code in a workspace.

        Args:
            workspace_id: Workspace ID
            query: Search query
            tags: Filter by tags
            languages: Filter by target languages

        Returns:
            List of matching shared codes
        """
        if workspace_id not in self.workspaces:
            return []

        workspace = self.workspaces[workspace_id]

        results = []
        query_lower = query.lower()

        for code in workspace.shared_codes:
            # Text search
            if query and not (
                query_lower in code.title.lower()
                or query_lower in code.description.lower()
                or query_lower in code.python_code.lower()
            ):
                continue

            # Tag filter
            if tags and not any(tag in code.tags for tag in tags):
                continue

            # Language filter
            if languages and not any(lang in code.target_languages for lang in languages):
                continue

            results.append(code)

        return results

    def export_workspace(self, workspace_id: str, output_file: str) -> bool:
        """
        Export workspace data.

        Args:
            workspace_id: Workspace ID
            output_file: Output file path

        Returns:
            Success status
        """
        if workspace_id not in self.workspaces:
            return False

        workspace = self.workspaces[workspace_id]

        try:
            with open(output_file, "w") as f:
                json.dump(asdict(workspace), f, indent=2)

            logger.info(f"Workspace '{workspace.name}' exported to {output_file}")
            return True

        except Exception as e:
            logger.error(f"Failed to export workspace: {e}")
            return False

    def import_workspace(self, input_file: str, user_id: str) -> Optional[str]:
        """
        Import workspace from file.

        Args:
            input_file: Input file path
            user_id: User ID of importer

        Returns:
            New workspace ID if successful
        """
        try:
            with open(input_file, "r") as f:
                data = json.load(f)

            # Generate new workspace ID
            new_workspace_id = str(uuid.uuid4())

            # Update metadata
            data["workspace_id"] = new_workspace_id
            data["created_by"] = user_id
            data["created_at"] = time.time()

            # Reconstruct and save
            members = [TeamMember(**member) for member in data["members"]]
            shared_codes = [SharedCode(**code) for code in data["shared_codes"]]
            reviews = [CodeReview(**review) for review in data["reviews"]]

            workspace = Workspace(
                workspace_id=new_workspace_id,
                name=data["name"],
                description=data["description"],
                created_by=user_id,
                created_at=time.time(),
                members=members,
                shared_codes=shared_codes,
                reviews=reviews,
                settings=data["settings"],
            )

            self.workspaces[new_workspace_id] = workspace
            self._save_workspace(workspace)

            logger.info(f"Workspace '{workspace.name}' imported as {new_workspace_id}")
            return new_workspace_id

        except Exception as e:
            logger.error(f"Failed to import workspace: {e}")
            return None


# Global instance
workspace_manager = CollaborativeWorkspaceManager()


def get_workspace_manager() -> CollaborativeWorkspaceManager:
    """Get the global workspace manager instance."""
    return workspace_manager
