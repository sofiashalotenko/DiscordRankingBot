import discord
import logging
from rankdb import conn,cursor

logging.basicConfig(level=logging.INFO)


####################
# HELPER FUNCTIONS #
####################

async def send_ranking(
    interaction: discord.Interaction,
    member: discord.Member,
    list_name: str
):

    list_id = get_list_id(list_name)

    if list_id is None:

        await interaction.response.send_message(
            f'"{list_name}" does not exist.'
        )

        return


    rows = get_rankings(
        member.id,
        list_id
    )

    if not rows:

        await interaction.response.send_message(
            f'{member.display_name} has not ranked "{list_name}" yet.'
        )

        return


    text = "\n".join(
        f"{position}. {item}"
        for item, position in rows
    )

    await interaction.response.send_message(
        f'**{list_name.upper()} ranked according to {member.display_name}**\n\n{text}'
    )

def get_rankings(
    user_id,
    list_id
):

    cursor.execute("""
    SELECT
        items.name,
        rankings.position
    FROM rankings
    JOIN items
        ON rankings.item_id = items.id
    WHERE
        rankings.user_id=?
        AND rankings.list_id=?
    """,
    (
        str(user_id),
        list_id
    ))

    rows = cursor.fetchall()

    return {
        item: position
        for item, position in rows
    }

def get_list_id(list_name):
    logging.info(
        f"Looking up list: {list_name}"
    )
    
    cursor.execute(
        "SELECT id FROM lists WHERE name=?",
        (list_name,)
    )

    row = cursor.fetchone()
    return row[0] if row else None

def get_item_id(list_id, item_name):
    logging.info(
        f"Looking up item: {item_name}"
    )
    
    cursor.execute(
        """
        SELECT id
        FROM items
        WHERE list_id=? AND name=?
        """,
        (list_id, item_name)
    )

    row = cursor.fetchone()
    return row[0] if row else None


##########################################
# DELETING LISTS AND ITEMS FUNCTIONALITY #
##########################################

class ConfirmDeleteView(discord.ui.View):

    def __init__(
        self,
        message,
        delete_callback
    ):
        super().__init__(timeout=60)

        self.message = message
        self.delete_callback = delete_callback


    @discord.ui.button(
        label="Confirm Delete"
    )
    async def confirm(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button
    ):

        self.delete_callback()
        conn.commit()

        await interaction.response.edit_message(
            content=f"{self.message}\n\nDeleted.",
            view=None
        )

    @discord.ui.button(
        label="Cancel"
    )
    async def cancel(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button
    ):

        await interaction.response.edit_message(
            content="Cancelled.",
            view=None
        )


def register_destructive_commands(bot):

    @bot.tree.command()
    async def ranklist_delete_item(
        interaction: discord.Interaction,
        list_name: str,
        item: str
    ):
        
        list_id = get_list_id(list_name)
        if list_id is None:
            await interaction.response.send_message(
                f'"{list_name}" does not exist.'
            )
            return

        item_id = get_item_id(list_id, item)
        if item_id is None:
            await interaction.response.send_message(
                f'"{item}" does not exist in "{list_name}".'
            )
            return

        def delete():
            cursor.execute(
                "DELETE FROM rankings WHERE item_id=?",
                (item_id,)
            )
            cursor.execute(
                "DELETE FROM items WHERE id=?",
                (item_id,)
            )

        await interaction.response.send_message(
            f'Delete "{item}"?',
            view=ConfirmDeleteView(
                item,
                delete
            ),
            ephemeral=True
        )

    @bot.tree.command()
    async def ranklist_delete_list(
        interaction: discord.Interaction,
        list_name: str
    ):

        list_id = get_list_id(list_name)
        if list_id is None:
            await interaction.response.send_message(
                f'"{list_name}" does not exist.'
            )
            return

        def delete():
            cursor.execute(
                "DELETE FROM rankings WHERE list_id=?",
                (list_id,)
            )

            cursor.execute(
                "DELETE FROM items WHERE list_id=?",
                (list_id,)
            )

            cursor.execute(
                "DELETE FROM lists WHERE id=?",
                (list_id,)
            )

        await interaction.response.send_message(
            f'Delete "{list_name}"?\n\n'
            'This cannot be undone.',
            view=ConfirmDeleteView(
                list_name,
                delete
            ),
            ephemeral=True
        )
