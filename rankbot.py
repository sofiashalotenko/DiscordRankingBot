import os
import discord
from dotenv import load_dotenv
from discord.ext import commands
from discord import app_commands
from rankdb import conn,cursor
from rankhelpers import register_destructive_commands, get_list_id, get_item_id, get_rankings, send_ranking

load_dotenv()

TOKEN=os.getenv("DISCORD_TOKEN")

intents=discord.Intents.default()

bot=commands.Bot(
    command_prefix="!",
    intents=discord.Intents.default()

)

ENABLE_DEV_COMMANDS = True
if ENABLE_DEV_COMMANDS:
    register_destructive_commands(bot)


class ComparisonView(discord.ui.View):

    def __init__(
        self,
        items,
        list_id,
        user_id
    ):
        super().__init__(timeout=200)

        self.items = items
        self.list_id = list_id
        self.user_id = user_id

        self.ranking = [items[0]]
        self.candidate = items[1]

        self.current_index = 2
        self.compare_index = 0
        
        self.update_buttons()


    def update_buttons(self):
        self.left_choice.label = (
            self.ranking[self.compare_index]
        )

        self.right_choice.label = (
            self.candidate
        )


    async def load_next_item(
        self,
        interaction
    ):

        if self.current_index >= len(self.items):
            text="\n".join(
                f"{i+1}. {item}"
                for i,item in enumerate(
                    self.ranking
                )
            )

            if self.current_index >= len( self.items ):
                await self.save_rankings()
                text="\n".join(
                    f"{i+1}. {item}"
                    for i,item in enumerate(
                        self.ranking
                    )
                )

                await interaction.response.edit_message(
                    content= "Saved!\n\n"+text,
                    view=None
                )

                return

            await interaction.response.edit_message(
                content=
                "Finished:\n\n"+text,
                view=None
            )
            return

        self.candidate = (
            self.items[self.current_index]
        )

        self.current_index += 1
        self.compare_index = 0
        self.update_buttons()

        await interaction.response.edit_message(
            content=
             f"Which do you prefer?\n\n"
             f"{self.ranking[self.compare_index]}"
             f"\nvs\n"
             f"{self.candidate}",
            view=self
        )  
        
        
    async def choose(
        self,
        interaction,
        winner
    ):

        current_item = (
            self.ranking[
                self.compare_index
            ]
        )

        if winner == self.candidate:
            self.ranking.insert(
                self.compare_index,
                self.candidate
            )

            await self.load_next_item(
                interaction
            )
            return

        self.compare_index += 1

        if self.compare_index >= len( self.ranking ):
            self.ranking.append( self.candidate )
            await self.load_next_item( interaction )
            return

        self.update_buttons()

        await interaction.response.edit_message(
            content=
             f"Which do you prefer?\n\n"
             f"{self.ranking[self.compare_index]}"
             f"\nvs\n"
             f"{self.candidate}",
            view=self
        )
            

    @discord.ui.button(label="LEFT")
    async def left_choice(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button
    ):

        await self.choose(
            interaction,
            self.ranking[
                self.compare_index
            ]
        )

    @discord.ui.button(label="RIGHT")
    async def right_choice(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button
    ):

        await self.choose(
            interaction,
            self.candidate
        )

    async def save_rankings(self):

        cursor.execute(
        """
        DELETE FROM rankings
        WHERE user_id=?
        AND list_id=?
        """,
        (
         self.user_id,
         self.list_id
         )
        )

        for position,item in enumerate(
            self.ranking,
            start=1
        ):

            item_id = get_item_id(
                self.list_id,
                item
            )

            cursor.execute(
            """
            INSERT INTO rankings
            (
            user_id,
            list_id,
            item_id,
            position
            )
            VALUES (?,?,?,?)
            """,
            (
             self.user_id,
             self.list_id,
             item_id,
             position
            ))

        conn.commit()
        

####################
@bot.event
async def on_ready():
    synced = await bot.tree.sync()
    print([cmd.name for cmd in synced])
    print("Ready")
    print(f"Synced {len(synced)}")
####################

####################
# DISCORD COMMANDS #
####################

@bot.tree.command()
async def ranklist_rank(
    interaction: discord.Interaction,
    list_name: str
):

    list_id = get_list_id(list_name)
    if list_id is None:
        await interaction.response.send_message(
            f'"{list_name}" does not exist.'
        )
        return

    cursor.execute(
    """
    SELECT name
    FROM items
    WHERE list_id=?
    """,
    (list_id,)
    )
    
    items = [
        row[0]
        for row in cursor.fetchall() 
    ]

    if len(items) < 2:
        await interaction.response.send_message(
            "Need at least two items."
        )
        if len(items) == 1:
            f'Congrats to "{row[0]}"...first place in the Only One Who Showed Up category!'
        if len(items) == 0:
            "Nothing to rank."
        return

    view = ComparisonView(
        items,
        list_id,
        str(interaction.user.id)
    )

    await interaction.response.send_message(
        "Which do you prefer?",
        view=view
    )

@bot.tree.command()
async def ranklist_create(
    interaction: discord.Interaction,
    name: str
):

    if get_list_id(name):
        await interaction.response.send_message(
            f'"{name}" already exists.'
        )
        return
    
    cursor.execute(
        "INSERT INTO lists(name,creator_id) VALUES(?,?)",
        (name,str(interaction.user.id))
    )

    conn.commit()

    await interaction.response.send_message(
        f"Created {name}"
    )

@bot.tree.command()
async def ranklist_show_lists(
    interaction: discord.Interaction
):
    
    cursor.execute(
        "SELECT name FROM lists"
    )
    
    rows = cursor.fetchall()
    
    text = "\n".join(
        row[0] for row in rows
    )
    
    await interaction.response.send_message(
        text or "No lists"
    )
    
    
@bot.tree.command()
async def ranklist_add_items(
    interaction: discord.Interaction,
    list_name: str,
    items: str
):
    list_id = get_list_id(list_name)
    if list_id is None:
        await interaction.response.send_message(
            f'"{list_name}" does not exist.'
        )
        return

    item_list = [
        x.strip()
        for x in items.split(",")
        if x.strip()
    ]
    added = []
    skipped = []

    for item in item_list:
        if get_item_id(list_id, item):
            skipped.append(item)
            continue
        
        cursor.execute(
            "INSERT INTO items(list_id,name) VALUES (?,?)",
            (list_id,item)
        )

        added.append(item)
        
    conn.commit()

    response = []
    if added:
        response.append(
            f"Added: {', '.join(added)}"
        )
        
    await interaction.response.send_message(
        "\n".join(response)
    )

@bot.tree.command()
async def ranklist_show_items(
    interaction: discord.Interaction,
    list_name: str
):

    list_id = get_list_id(list_name)
    if list_id is None:
        await interaction.response.send_message(
            f'"{list_name}" does not exist.'
        )
        return

    cursor.execute("""
    SELECT items.name
    FROM items
    JOIN lists
     ON items.list_id=lists.id
    WHERE lists.name=?
    """,(list_name,))

    rows=cursor.fetchall()
    if not rows:
        await interaction.response.send_message(
            f'"{list_name}" has no items yet.'
        )
        return

    text="\n".join(
        x[0] for x in rows
    )

    await interaction.response.send_message(text)

@bot.tree.command()
async def ranklist_show_ranking(
    interaction: discord.Interaction,
    list_name: str,
    member: discord.Member = None
):

    if member is None:
        member = interaction.user

    await send_ranking(
        interaction,
        member,
        list_name
    )


@bot.tree.command()
async def ranklist_compare(
    interaction: discord.Interaction,
    list_name: str,
    member: discord.Member
):

    if member.id == interaction.user.id:
        await send_ranking(
            interaction,
            interactoin.user,
            list_name
        )
        return
    

    list_id = get_list_id(list_name)
    if list_id is None:
        await interaction.response.send_message(
            f'"{list_name}" does not exist.'
        )
        return

    mine = get_rankings(
        interaction.user.id,
        list_id
    )

    if not mine:
        await interaction.response.send_message(
            f'"{interaction.user.id}"...you have not yet ranked "{list_name}" so maybe do that first.'
        )
        return

    if not theirs:
        await interaction.response.send_message(
            f'"{member} has not yet ranked "{list_name}". maybe you could ask them to.'
        )
        return


    theirs = get_rankings(
        member.id,
        list_id
    )

    max_rows = max(
        len(mine),
        len(theirs)
    )

    lines = []
    header = (
        f"{'You':<25}"
        f"{member.display_name:<25}"
    )

    lines.append(header)
    lines.append("-"*50)

    for i in range(max_rows):
        left = ""
        right = ""

        if i < len(mine):
            item,pos = mine[i]
            left = (
                f"{pos}. {item}"
            )

        if i < len(theirs):
            item,pos = theirs[i]
            right = (
                f"{pos}. {item}"
            )

        lines.append(
            f"{Left:<25}"
            f"{right:<25}"
        )

        text = "\n".join(lines)

        await interaction.response.send_message(
            f"```{text}```"
        )

bot.run(TOKEN)
